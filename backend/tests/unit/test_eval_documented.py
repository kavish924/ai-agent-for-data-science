"""Documented problems in real tables (Spec 10 NFR-29)."""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from app.llm.client import LLMError
from app.llm.fake import RuleBasedLLM
from app.services.profiler import profile_dataframe
from eval import documented, paper_fixes


@pytest.fixture
def table():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 200)
    df = pd.DataFrame({"pid": range(200), "time": y * 10 + rng.random(200), "age": rng.integers(20, 80, 200),
                       "bmi": rng.random(200), "site": "a", "died": y})
    entry = {"name": "t", "target": "died", "task": "classification", "documented": ["time"],
             "either": {"pid": "identifier"}, "other_targets": []}
    return df, entry


def _drop(*names):
    return [{"op": "drop_column", "column": None, "params": {"columns": list(names)}}]


def test_nfr_ac74_table_list_has_quotes_links_and_hashes():
    doc = documented.load()
    assert len(doc["tables"]) >= 8 and doc["rejected"] and doc["selection"]["tables_read"] == 208
    for e in doc["tables"]:
        assert e["documented"] and all(e["quotes"]) and len(e["sha256"]) == 64
        assert e["documentation"].startswith("https://archive.ics.uci.edu/dataset/")
        assert not set(e["documented"]) & {*e["either"], *e["other_targets"], e["target"]}


def test_nfr_ac74_the_sheet_a_person_reads_is_the_list_that_runs():
    doc = documented.load()
    sheet = documented.REVIEW.read_text(encoding="utf-8")
    assert sheet == documented.to_review(doc)
    assert all(" ".join(q.split()) in sheet for e in doc["tables"] for q in e["quotes"])


def test_nfr_ac74_fetch_refuses_a_changed_file(tmp_path):
    good = b"a,b\n1,2\n"
    entry = {"name": "t", "url": "u", "sha256": hashlib.sha256(good).hexdigest()}
    documented.fetch([entry], tmp_path, download=lambda url: good)
    assert (tmp_path / "t.csv").read_bytes() == good
    (tmp_path / "t.csv").unlink()
    with pytest.raises(ValueError, match="differs"):
        documented.fetch([entry], tmp_path, download=lambda url: good + b"3,4\n")
    assert not (tmp_path / "t.csv").exists()


def test_nfr_ac75_score_counts_documented_and_useful_columns(table):
    df, entry = table
    assert documented.score(df, _drop("time", "pid", "site"), entry) == {
        "documented_removed": 1.0, "useful_removed": [], "useful": 2}
    assert documented.score(df, _drop("age"), entry) == {
        "documented_removed": 0.0, "useful_removed": ["age"], "useful": 2}


def test_nfr_ac75_failed_plan_scores_zero_and_provider_failure_is_left_out(table):
    df, entry = table
    runs = [documented.record("llm", "original", df, entry, {"status": s, "steps": []}, i)
            for i, s in enumerate(("failed", "not_run"), 1)]
    assert runs[0]["score"]["documented_removed"] == 0.0 and runs[1]["score"] is None
    row = documented.summarize(runs)["llm/original"]
    assert (row["runs"], row["not_run"], row["failed"], row["removed"]) == (1, 1, 1, 0.0)


def test_nfr_ac75_sign_test_is_exact():
    assert documented.sign_test(6, 0) == pytest.approx(0.03125)
    assert documented.sign_test(5, 0) == pytest.approx(0.0625)
    assert documented.sign_test(0, 0) == 1.0


def test_nfr_ac76_neutral_names_change_every_name_but_the_target(table):
    df, entry = table
    out, renamed = documented.neutral(df, entry)
    assert out.columns[-1] == "died" and all(c.startswith("field_") for c in out.columns[:-1])
    assert (out.to_numpy() == df.to_numpy()).all()
    assert renamed["documented"] == [out.columns[1]] and list(renamed["either"]) == [out.columns[0]]


def test_nfr_ac76_asked_adds_one_sentence_to_the_production_prompt(table):
    df, _ = table
    seen = []

    class Spy(RuleBasedLLM):
        def generate_json(self, *, system, prompt):
            seen.append((system, prompt))
            return super().generate_json(system=system, prompt=prompt)

    profile = profile_dataframe("t", df)
    documented.plan(Spy(), profile, "died", "original")
    documented.plan(Spy(), profile, "died", "asked")
    assert seen[0][0] == seen[1][0]
    assert seen[1][1].replace(documented.ASK + "\n\n", "", 1) == seen[0][1] != seen[1][1]


@pytest.mark.parametrize("threshold", documented.THRESHOLDS.values())
def test_nfr_ac77_single_column_rule_finds_a_giveaway_only(table, threshold):
    df, entry = table
    steps = documented.single_column_rule(df, entry["target"], entry["task"], threshold)
    assert steps[0]["params"]["columns"] == ["time"]
    numeric = df.assign(total=df["bmi"] * 3 + 1).drop(columns="time")
    steps = documented.single_column_rule(numeric, "total", "regression", threshold)
    assert steps[0]["params"]["columns"] == ["bmi"]


def test_nfr_ac77_no_giveaway_means_no_step(table):
    df, entry = table
    assert documented.single_column_rule(df.drop(columns="time"), "died", "classification", 0.8) == []


def test_nfr_ac75_suite_covers_offline_arms_and_stays_incomplete_without_answers(table):
    df, entry = table

    class Down(RuleBasedLLM):
        def generate_json(self, *, system, prompt):
            raise LLMError("cache:miss")

    offline = documented.run_suite([(entry, df)])
    assert {r["planner"] for r in offline["runs"]} == set(documented.OFFLINE) and offline["complete"]
    report = documented.run_suite([(entry, df)], make_llm=lambda run: Down(), runs=1)
    assert report["complete"] is False
    assert "single_column_strict" in documented.to_markdown(offline)


def test_nfr_ac78_steps_wait_until_a_person_checked_the_list(monkeypatch):
    steps = {s.name: s for s in paper_fixes.build_steps()}
    names = [f"documented-{m}" for m in ("qwen", "llama", "flash-lite")]
    assert list(steps).index(names[-1]) < list(steps).index("flash")
    monkeypatch.setattr(documented, "is_checked", lambda: False)
    assert all("checked" in (paper_fixes.ready(steps[n]) or "") for n in names)
    monkeypatch.setattr(documented, "is_checked", lambda: True)
    monkeypatch.setattr(paper_fixes, "gemini_configured", lambda: True)
    assert paper_fixes.ready(steps[names[-1]]) is None


def test_nfr_ac74_read_skips_a_malformed_line_and_rows_without_a_target(tmp_path):
    (tmp_path / "t.csv").write_text("a,other,y\n1,5,0\n,1,2,\n3,5,\n4,5,1\n", encoding="utf-8")
    df = documented.read({"name": "t", "target": "y", "other_targets": ["other"]}, tmp_path)
    assert df.to_dict("list") == {"a": [1, 4], "y": [0, 1]}


def test_nfr_ac80_asked_neutral_adds_the_sentence_and_hides_the_names(table):
    df, entry = table
    seen = {}

    class Spy(RuleBasedLLM):
        def generate_json(self, *, system, prompt):
            seen[variant] = (system, prompt)
            return super().generate_json(system=system, prompt=prompt)

    for variant in ("neutral", "asked_neutral"):
        documented.run_suite([(entry, df)], make_llm=lambda run: Spy(), variants=(variant,))
    (system, plain), (asked_system, asked) = seen["neutral"], seen["asked_neutral"]
    assert system == asked_system
    assert asked.replace(documented.ASK + "\n\n", "", 1) == plain != asked
    profile = asked.split(documented.PROFILE_MARKER, 1)[1]
    assert not [c for c in ("pid", "time", "age", "bmi", "site") if f'"{c}"' in profile]
    assert '"died"' in profile and '"field_2"' in profile


def test_nfr_ac80_only_the_chosen_variant_runs_into_its_own_file(table, tmp_path, monkeypatch):
    df, entry = table
    monkeypatch.setattr(documented, "load", lambda: {"tables": [entry], "checked": True})
    monkeypatch.setattr(documented, "fetch", lambda entries: None)
    monkeypatch.setattr(documented, "read", lambda e: df)
    monkeypatch.setattr(documented.provider, "live_llm", lambda args: RuleBasedLLM())
    out = tmp_path / "out"
    code = documented.main(["--live", "--cache", str(tmp_path / "cache"), "--runs", "2",
                            "--min-interval", "0", "--variant", "asked_neutral", "--out", str(out)])
    stem = f"documented-{documented.provider.slug(RuleBasedLLM().model)}-asked_neutral"
    assert code == 0 and {f.name for f in out.iterdir()} == {f"{stem}.json", f"{stem}.md"}
    report = json.loads((out / f"{stem}.json").read_text(encoding="utf-8"))
    assert [r["variant"] for r in report["runs"] if r["planner"] == "llm"] == ["asked_neutral"] * 2
    assert "llm/asked_neutral" in report["summary"] and report["complete"]


def test_nfr_ac80_steps_run_flash_lite_first_and_before_the_daily_step(monkeypatch):
    steps = {s.name: s for s in paper_fixes.build_steps()}
    names = [f"asked-neutral-{m}" for m in ("flash-lite", "qwen", "llama")]
    order = list(steps)
    assert [n for n in order if n in names] == names and order.index(names[-1]) < order.index("flash")
    for n in names:
        assert steps[n].command[-2:] == ["--variant", "asked_neutral"]
        assert steps[n].result.name.endswith("-asked_neutral.json")
    monkeypatch.setattr(documented, "is_checked", lambda: False)
    assert all("checked" in (paper_fixes.ready(steps[n]) or "") for n in names)
