"""Spec 10 NFR-28: outside cleaning tools, tried with a stand-in tool (AC-64, AC-65)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from eval import corrupt, external

STAND_IN = '''
import json, os, subprocess, sys, time
from pathlib import Path
import pandas as pd
if sys.argv[1] == "--probe":
    print(json.dumps({"tool": "stand-in", "version": "1.0", "commit": "abc", "python": "3", "packages": {}}))
    sys.exit(0)
work = Path(sys.argv[1])
job = json.loads((work / "job.json").read_text(encoding="utf-8"))
here = Path(__file__).parent
with open(here / "calls.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps({"seed": job["seed"], "files": sorted(p.name for p in work.iterdir()),
                        "columns": list(pd.read_csv(work / "in.csv").columns),
                        "keys": [k for k in os.environ if "KEY" in k or "TOKEN" in k]}) + "\\n")
mode = (here / "mode.txt").read_text()
df = pd.read_csv(work / "in.csv")
if mode == "crash":
    raise RuntimeError("the tool broke \\u00e9")
if mode == "exit0":
    sys.exit(0)
if mode == "garbage":
    (work / "out.csv").write_bytes(b"\\xff\\xfe\\x00not a table")
    sys.exit(0)
if mode == "slow":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    (here / "child.txt").write_text(str(child.pid))
    time.sleep(60)
rows = df.drop_duplicates()
out = rows.drop(columns=["record_id"]).iloc[::-1]          # reorder: the target must follow its row
out = out.fillna({c: 0 for c in out.columns if pd.api.types.is_numeric_dtype(out[c])})
index = list(out.index)
if mode == "bad_rows":
    index[0] = 10**6
out.insert(0, "__row__", index)
out.to_csv(work / "out.csv", index=False)
(work / "info.json").write_text(json.dumps({"note": "done"}))
'''


def _running(pid: int) -> bool:
    if sys.platform == "win32":
        listed = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True).stdout
        return str(pid) in listed
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat = Path(f"/proc/{pid}/stat")
    return not (stat.exists() and stat.read_text().rsplit(")", 1)[1].split()[0] == "Z")


@pytest.fixture
def bench(tmp_path, monkeypatch):
    rng = np.random.default_rng(0)
    n = 120
    golden = {}
    data = tmp_path / "data"
    data.mkdir()
    for k, name in enumerate(("one", "two")):
        df = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n), "c": rng.normal(size=n),
                           "city": rng.choice(["north", "süd"], size=n),
                           "label": rng.choice(["yes", "no"], size=n)})
        frame, entry = corrupt.corrupt(df, "label", k)
        frame.to_csv(data / f"{name}__s1.csv", index=False, encoding="utf-8")
        golden[f"{name}__s1.csv"] = {"source": f"{name}.csv", "seed": 1, **entry}
    (data / "golden.json").write_text(json.dumps({"datasets": golden}), encoding="utf-8")
    tool = tmp_path / "tool"
    tool.mkdir()
    (tool / "runner.py").write_text(STAND_IN, encoding="utf-8")
    (tool / "mode.txt").write_text("ok")
    spec = external.Tool(runner=tool / "runner.py", setting="s", seeds=(0, 1), needs_target=False,
                         claims=frozenset({"duplicates", "missing"}), around=("the target is held out",))
    monkeypatch.setitem(external.TOOLS, "stand-in", spec)
    monkeypatch.setenv("SOME_API_KEY", "secret")

    class Bench:
        out = tmp_path / "out"
        folder = tool

        def __init__(self):
            self.data = data

        def run(self, mode="ok", *extra):
            (tool / "mode.txt").write_text(mode)
            code = external.main(["--tool", "stand-in", "--python", sys.executable, "--golden",
                                  str(data / "golden.json"), "--out", str(self.out), *extra])
            assert code == 0
            return json.loads((self.out / "external-stand-in.json").read_text(encoding="utf-8"))

        def calls(self):
            path = tool / "calls.jsonl"
            return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    return Bench()


def test_nfr_ac64_scores_the_tools_frame_and_reports_both_fix_rates(bench):
    report = bench.run()
    assert len(report["runs"]) == 4 and report["summary"]["failures"] == 0
    for run in report["runs"]:
        fixed = run["outcome"]["fixed"]
        assert fixed["id_column"] and fixed["missing"] and not fixed["leak"] and not fixed["constant"]
        assert run["fix_rate_claimed"] == pytest.approx((fixed["duplicates"] + fixed["missing"]) / 2)
        damage = run["outcome"]["damage"]
        assert not damage["target_dropped"] and not damage["target_values_changed"]
    s = report["summary"]
    assert s["fix_rate"][0] != s["fix_rate_claimed"][0] and s["claims"] == ["duplicates", "missing"]
    assert report["tool"]["commit"] == "abc" and report["around"] == ["the target is held out"]
    text = (bench.out / "external-stand-in.md").read_text(encoding="utf-8")
    assert "the target is held out" in text and "claims" in text and "abc" in text


def test_nfr_ac64_target_goes_back_to_its_own_row(bench):
    golden = json.loads((bench.data / "golden.json").read_text(encoding="utf-8"))["datasets"]["one__s1.csv"]
    frame = pd.read_csv(bench.data / "one__s1.csv")
    got = external.run_tool(external.TOOLS["stand-in"], sys.executable, frame, golden, seed=0, limit=60)
    after = got["cleaned"]
    assert got["status"] == "ok" and len(after) == len(frame.drop_duplicates())
    assert (after["label"] == after["label_copy"]).all()  # the stand-in reversed the rows
    assert set(after.columns) == set(frame.columns) - {"record_id"}


def test_nfr_ac64_target_stays_out_of_the_tools_input(bench, monkeypatch):
    bench.run("ok", "--only", "one__s1.csv")
    for call in bench.calls():
        assert "label" not in call["columns"] and call["files"] == ["in.csv", "job.json"]
        assert call["keys"] == []
    # a tool that learns from the target gets it as a file of its own
    spec = external.TOOLS["stand-in"]
    monkeypatch.setitem(external.TOOLS, "stand-in", replace(spec, needs_target=True))
    bench.run("ok", "--only", "two__s1.csv")
    assert bench.calls()[-1]["files"] == ["in.csv", "job.json", "target.csv"]
    assert "label" not in bench.calls()[-1]["columns"]


def test_nfr_ac64_second_run_reuses_finished_tables(bench):
    first = bench.run("ok", "--only", "one__s1.csv")
    assert len(bench.calls()) == 2 and len(first["runs"]) == 2
    second = bench.run()
    assert len(bench.calls()) == 4 and len(second["runs"]) == 4
    assert bench.run()["runs"] == second["runs"] and len(bench.calls()) == 4
    bench.run("ok", "--limit", "500")  # another limit is another experiment
    assert len(bench.calls()) == 8


@pytest.mark.parametrize("mode,status", [("crash", "crashed"), ("exit0", "unreadable"),
                                         ("garbage", "unreadable"), ("bad_rows", "unreadable")])
def test_nfr_ac65_failure_is_counted_on_the_unchanged_table(bench, mode, status):
    report = bench.run(mode)
    assert [r["status"] for r in report["runs"]] == [status] * 4
    assert report["summary"]["failures"] == 4 and report["summary"]["runs"] == 4
    assert report["summary"]["fix_rate"][0] == 0.0 and report["summary"]["damaged"] == 0.0
    assert report["summary"]["failed_by_status"][status] == 4
    assert all(r["error"] for r in report["runs"])
    if mode == "crash":
        assert "the tool broke" in report["runs"][0]["error"]


def test_nfr_ac65_time_limit_kills_the_tool_and_its_children(bench):
    start = time.perf_counter()
    report = bench.run("slow", "--only", "one__s1.csv", "--limit", "3")
    assert time.perf_counter() - start < 40
    assert [r["status"] for r in report["runs"]] == ["timeout"] * 2
    assert not _running(int((bench.folder / "child.txt").read_text()))


def test_nfr_ac65_a_broken_setup_is_no_failure_of_the_tool(bench, tmp_path, capsys):
    (bench.folder / "runner.py").write_text("import no_such_module\n")
    code = external.main(["--tool", "stand-in", "--python", sys.executable, "--golden",
                          str(tmp_path / "data" / "golden.json"), "--out", str(bench.out)])
    assert code == 2 and "no_such_module" in capsys.readouterr().out
    assert not (bench.out / "external-stand-in.json").exists()


def test_nfr_ac65_saved_errors_do_not_name_the_users_folders(monkeypatch, tmp_path):
    monkeypatch.setattr(external.Path, "home", classmethod(lambda cls: tmp_path / "someone"))
    text = f'File "{tmp_path / "someone"}/project/x.py", line 1'
    assert "someone" not in external.without_home(text) and "x.py" in external.without_home(text)


def test_nfr_ac64_learn2clean_uses_the_four_tutorial_actions_and_says_so():
    source = external.TOOLS["learn2clean"].runner.read_text(encoding="utf-8")
    four = ("ExactDeduplicator", "MeanImputer", "MFImputer", "IQROutlierCleaner")
    assert "ACTIONS = (" + ", ".join(f'"{a}"' for a in four) + ")" in source
    said = " ".join(external.TOOLS["learn2clean"].around)
    assert "all 18" in said and "time" in said and "four" in said
