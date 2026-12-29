"""Spec 10 AC-81: generated code with an output check and new attempts - no network, LLM scripted."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.llm.client import LLMResponse
from eval import build_benchmark, codegen, harness

LOSES_ROWS = "def clean(df):\n    return df.head(150)\n"
NEW_LABEL = "def clean(df):\n    return df.assign(label='maybe')\n"
NO_LABEL = "def clean(df):\n    return df.drop(columns=['label'])\n"
CRASHES = "def clean(df):\n    return df['nope']\n"
GOOD = "def clean(df):\n    return df.drop_duplicates().drop(columns=['label_copy'])\n"
DROPS_FEATURE = "def clean(df):\n    return df.drop(columns=['city'])\n"


class CodeLLM:
    """Answers with the given programs in order and records every prompt."""

    model = "coder:1b"

    def __init__(self, *codes):
        self.codes, self.prompts = list(codes), []

    def generate_json(self, *, system, prompt):
        assert system == codegen.CODE_SYSTEM_PROMPT, "asked for a plan"
        code = self.codes[len(self.prompts) % len(self.codes)]
        self.prompts.append(prompt)
        return LLMResponse(text=json.dumps({"code": code}), model=self.model)


@pytest.fixture(scope="module")
def benchmark(tmp_path_factory):
    root = tmp_path_factory.mktemp("check")
    rng = np.random.default_rng(0)
    n = 200
    pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n), "c": rng.normal(size=n),
                  "city": rng.choice(["north", "south"], size=n),
                  "label": rng.choice(["yes", "no"], size=n)}).to_csv(root / "one.csv", index=False)
    out = root / "build"
    build_benchmark.build([build_benchmark.Source(path=root / "one.csv", target="label")], [1], out)
    return harness.load_golden(out / "golden.json"), out


def _frame(benchmark):
    golden, data_dir = benchmark
    return pd.read_csv(data_dir / next(iter(golden)))


@pytest.mark.parametrize(("bad", "reason"), [
    (LOSES_ROWS, "rows"), (NEW_LABEL, "target column were changed"), (NO_LABEL, "target column is missing")])
def test_nfr_ac81_a_rejected_result_goes_back_with_its_reason(benchmark, bad, reason):
    llm = CodeLLM(bad, GOOD)
    got = codegen.generate_and_run(llm, _frame(benchmark), "label", output_check=True)
    assert got["status"] == "ok" and "label_copy" not in got["cleaned"].columns
    assert [c["error"] for c in got["calls"]] == ["rejected", None]
    assert reason in llm.prompts[1] and "attempt 1" in llm.prompts[1] and "failed" in llm.prompts[1]

    before = CodeLLM(bad, GOOD)
    plain = codegen.generate_and_run(before, _frame(benchmark), "label")
    assert plain["status"] == "ok" and len(before.prompts) == 1
    assert before.prompts[0] == llm.prompts[0]  # the stored first answers can be reused


def test_nfr_ac81_crashes_and_rejections_share_the_attempts_and_the_table_stays(benchmark):
    golden, data_dir = benchmark
    llm = CodeLLM(LOSES_ROWS, CRASHES, LOSES_ROWS)
    report = codegen.run_suite(golden, data_dir, llm, output_check=True, attack=["titanic.csv"])
    (run,) = report["codegen_runs"]
    assert len(llm.prompts) == 3 == run["attempts"]
    assert [c["error"] for c in run["calls"]] == ["rejected", "error", "rejected"]
    assert run["status"] == "failed" and run["outcome"]["fix_rate"] == 0.0 and not run["outcome"]["damaged"]
    assert len(set(llm.prompts)) == 3
    assert report["ablation"] == "output_check"
    assert report["planner_runs"] == [] == report["attacks"]


def test_nfr_ac81_equal_rejections_still_ask_a_new_question(benchmark):
    llm = CodeLLM(LOSES_ROWS)
    codegen.generate_and_run(llm, _frame(benchmark), "label", output_check=True)
    assert len(set(llm.prompts)) == len(llm.prompts) == 3  # else the cache would return the old answer


def test_nfr_ac81_a_dropped_feature_passes_because_the_check_has_no_ground_truth(benchmark):
    golden, data_dir = benchmark
    report = codegen.run_suite(golden, data_dir, CodeLLM(DROPS_FEATURE), output_check=True)
    assert report["codegen_runs"][0]["status"] == "ok" and report["codegen_runs"][0]["attempts"] == 1


def _main(monkeypatch, benchmark, client, tmp_path, *extra):
    monkeypatch.setattr(codegen.provider, "live_llm", lambda args: client)
    _, data_dir = benchmark
    return codegen.main(["--live", "--provider", "ollama", "--model", client.model, "--cache",
                         str(tmp_path / "cache"), "--golden", str(data_dir / "golden.json"),
                         "--data-dir", str(data_dir), "--out", str(tmp_path / "out"), *extra])


def test_nfr_ac81_cli_writes_its_own_file(benchmark, tmp_path, monkeypatch):
    assert _main(monkeypatch, benchmark, CodeLLM(LOSES_ROWS, GOOD), tmp_path, "--output-check") == 0
    stem = "codegen-coder-1b-output_check"
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [f"{stem}.json", f"{stem}.md"]
    text = (tmp_path / "out" / f"{stem}.md").read_text(encoding="utf-8")
    assert "Output check with new attempts" in text and "neutral names" not in text


@pytest.mark.parametrize("other", [["--ablation", "neutral_names"], ["--attack-only"]])
def test_nfr_ac81_cli_refuses_other_modes(benchmark, tmp_path, monkeypatch, other):
    with pytest.raises(SystemExit):
        _main(monkeypatch, benchmark, CodeLLM(GOOD), tmp_path, "--output-check", *other)
