"""Spec 10 NFR-19: downstream utility (RQ2) - offline, rule-based planner."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.llm.client import LLMError
from app.llm.fake import RuleBasedLLM, ScriptedLLM
from app.schemas.plan import PlanIn
from app.services.gate import validate_plan
from app.services.profiler import profile_dataframe
from eval import downstream


@pytest.fixture(scope="module")
def source():
    rng = np.random.default_rng(0)
    n = 400
    a, b, c, d = (rng.normal(size=n) for _ in range(4))
    city = rng.choice(["north", "south", "east"], size=n)
    signal = a + b + 0.5 * c + (city == "north") * 0.8 + rng.normal(scale=0.5, size=n)
    return pd.DataFrame({"a": a, "b": b, "c": c, "d": d, "city": city,
                         "label": np.where(signal > 0, "yes", "no")})


def test_nfr_ac23_test_rows_are_clean_disjoint_and_deterministic(source):
    df = source.assign(row_key=np.arange(len(source)) * 1.5)
    first = downstream.prepare(df, "label", seed=1, scenario="full", max_rows=300)
    again = downstream.prepare(df, "label", seed=1, scenario="full", max_rows=300)
    pd.testing.assert_frame_equal(first.train, again.train)
    pd.testing.assert_frame_equal(first.test, again.test)

    assert len(first.clean_train) + len(first.test) == 300
    assert not set(first.clean_train["row_key"]) & set(first.test["row_key"])
    expected = df.set_index("row_key").loc[first.test["row_key"], ["a", "b", "city", "label"]]
    got = first.test.set_index("row_key")[["a", "b", "city", "label"]]
    pd.testing.assert_frame_equal(got, expected, check_dtype=False)
    assert "label_copy" in first.train
    assert set(first.train.columns) == set(first.test.columns)
    for column in set(first.train.columns) - set(df.columns):
        assert first.test[column].isna().all()


def test_nfr_ac23_no_leak_scenario_has_no_target_copy(source):
    prepared = downstream.prepare(source, "label", seed=1, scenario="no_leak", max_rows=300)
    assert "label_copy" not in prepared.train and "label_copy" not in prepared.test
    assert all(e.get("column") != "label_copy" for e in prepared.golden["expected"])


def test_nfr_ac24_every_arm_is_scored_and_leakage_shows_as_optimism(source):
    run = downstream.run_one("toy", source, "label", seed=1, scenario="full", llm=RuleBasedLLM())
    arms = run["arms"]
    assert set(arms) == set(downstream.ARMS)
    for name, arm in arms.items():
        assert arm["status"] == "ok", (name, arm)
        assert arm["cv"] is not None and arm["test"] is not None
    assert arms["raw"]["optimism"] > arms["golden"]["optimism"]
    assert arms["golden"]["test"] > arms["raw"]["test"]


def test_nfr_ac24_golden_and_baseline_steps_pass_the_gate(source):
    prepared = downstream.prepare(source, "label", seed=2, scenario="full", max_rows=300)
    profile = profile_dataframe("t", prepared.train)
    for steps in (downstream.golden_steps(prepared.golden, profile),
                  downstream.baseline_steps(profile, "label")):
        assert steps
        assert validate_plan(PlanIn.model_validate({"steps": steps}), profile, target="label") == []


def _run(source_name, seed, raw, golden, status="ok"):
    def arm(value, state="ok"):
        ok = state == "ok"
        return {"status": state, "cv": value if ok else None, "test": value if ok else None,
                "optimism": 0.0 if ok else None}

    return {"source": source_name, "seed": seed, "scenario": "full", "problem": "classification",
            "arms": {"raw": arm(raw), "golden": arm(golden, status)}}


def test_nfr_ac25_seeds_are_averaged_per_source_and_failures_counted():
    runs = [_run("A", 1, 0.5, 0.7), _run("A", 2, 0.5, 0.9), _run("B", 1, 0.6, 0.5),
            _run("C", 1, 0.4, 0.4), _run("D", 1, 0.4, 0.0, status="failed")]
    summary = downstream.aggregate(runs)
    row = summary["full"]["classification"]["golden"]
    assert row["sources"] == 3 and row["failed_runs"] == 1
    assert row["mean_diff"] == pytest.approx((0.3 - 0.1 + 0.0) / 3, abs=1e-4)  # A counts once
    assert (row["wins"], row["ties"], row["losses"]) == (1, 1, 1)
    assert row["ci"][0] <= row["mean_diff"] <= row["ci"][1]
    assert summary == downstream.aggregate(runs)


def test_nfr_ac26_failing_planner_only_fails_the_agent_arms(source):
    llm = ScriptedLLM([LLMError("down")] * 10)
    arms = downstream.run_one("toy", source, "label", seed=1, scenario="no_leak", llm=llm)["arms"]
    assert {n for n, a in arms.items() if a["status"] == "failed"} == {"agent", "agent_reviewed"}
    assert arms["agent"]["error"]


def test_nfr_ac26_suite_is_reproducible_and_names_the_planner(source, tmp_path):
    sources = [downstream.SourceData("toy", source, "label", None)]
    kwargs = {"seeds": [1], "scenarios": ["no_leak"], "max_rows": 250}
    first = downstream.run_suite(sources, RuleBasedLLM(), **kwargs)
    second = downstream.run_suite(sources, RuleBasedLLM(), **kwargs)
    assert downstream.comparable(first) == downstream.comparable(second)
    json_path, md_path = downstream.write_results(first, tmp_path)
    assert json.loads(json_path.read_text(encoding="utf-8"))["planner"] == "rule-based-fake"
    assert "rule-based-fake" in md_path.read_text(encoding="utf-8")


def test_nfr_ac39_provider_down_makes_agent_arms_not_run(source, monkeypatch):
    from eval.llm_cache import PatientLLM

    monkeypatch.setattr("eval.llm_cache._sleep", lambda s: None)
    llm = PatientLLM(ScriptedLLM([LLMError("down", status=503)] * 10), waits=(1,))
    run = downstream.run_one("toy", source, "label", seed=1, scenario="no_leak", llm=llm)
    arms = run["arms"]
    assert {n for n, a in arms.items() if a["status"] == "not_run"} == {"agent", "agent_reviewed"}
    assert all(arms[n]["status"] == "ok" for n in ("clean", "raw", "baseline", "golden"))
    row = downstream.aggregate([run])["no_leak"]["classification"]["agent"]
    assert row["not_run"] == 1 and row["failed_runs"] == 0


def test_nfr_ac55_downstream_prompts_keep_the_profile_without_the_check(source):
    prompts = []

    class Recorder(RuleBasedLLM):
        def generate_json(self, *, system, prompt):
            prompts.append(prompt)
            return super().generate_json(system=system, prompt=prompt)

    downstream.run_one("toy", source, "label", seed=1, scenario="full", llm=Recorder())
    assert prompts and all("label_copy" in p and "target_cop" not in p for p in prompts)
