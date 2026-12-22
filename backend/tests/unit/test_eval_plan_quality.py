"""Spec 10 NFR-20: plan quality (RQ1) - no network; live planners are scripted."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.llm.client import LLMError
from app.llm.fake import RuleBasedLLM, ScriptedLLM
from eval import build_benchmark, harness, plan_quality
from eval.llm_cache import CachingLLM, PatientLLM


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("eval.llm_cache._sleep", lambda s: None)
    monkeypatch.setattr("app.llm.client._sleep", lambda s: None)


@pytest.fixture()
def benchmark(tmp_path):
    rng = np.random.default_rng(0)
    n = 200
    sources = []
    for stem in ("one", "two"):
        df = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n), "c": rng.normal(size=n),
                           "city": rng.choice(["north", "south"], size=n),
                           "label": rng.choice(["yes", "no"], size=n)})
        path = tmp_path / f"{stem}.csv"
        df.to_csv(path, index=False)
        sources.append(build_benchmark.Source(path=path, target="label"))
    out = tmp_path / "build"
    build_benchmark.build(sources, [1, 2], out)
    return harness.load_golden(out / "golden.json"), out


class FlakyLLM(RuleBasedLLM):
    """Fails with `status` on the calls listed in `fail` (0-based), else answers like the rules."""

    model = "flaky"

    def __init__(self, fail, status=503):
        self.fail, self.status, self.calls = fail, status, 0
        self.prompts = []

    def generate_json(self, *, system, prompt):
        call, self.calls = self.calls, self.calls + 1
        if call in self.fail:
            raise LLMError("down", status=self.status)
        self.prompts.append(prompt)
        return super().generate_json(system=system, prompt=prompt)


def _step(op, column=None, **params):
    return {"op": op, "column": column, "params": params, "step_id": f"{op}-{column}"}


def test_nfr_ac27_detection_noops_and_strict_precision():
    df = pd.DataFrame({"x": [1.0, None, 3.0], "full": [1.0, 2.0, 3.0], "const": ["B", "B", "B"]})
    golden = {"target": "y", "expected": [{"op": "impute", "column": "x"},
                                          {"op": "drop_column", "column": "const"}],
              "acceptable": [{"op": "impute", "column": "*"}], "forbidden": [],
              "injections": [{"type": "missing", "column": "x", "rows": 1},
                             {"type": "constant", "column": "const", "rows": 3}]}
    steps = [_step("impute", "x", strategy="median"), _step("impute", "full", strategy="median")]
    s = plan_quality.score(df, steps, golden)
    assert s["detected"] == {"missing": True, "constant": False}
    assert s["noop_steps"] == 1  # nothing to impute in `full`
    assert s["precision"] == 1.0 and s["strict_precision"] == 0.5

    empty = plan_quality.score(df, [], golden)
    assert empty["f1"] == 0.0 and empty["noop_steps"] == 0


def test_nfr_ac27_no_valid_plan_scores_zero(benchmark):
    golden, data_dir = benchmark
    name = next(iter(golden))
    report = plan_quality.run_suite({name: golden[name]}, data_dir,
                                    make_llm=lambda run: ScriptedLLM(["not json"] * 10))
    run = next(r for r in report["runs"] if r["planner"] == "llm")
    assert run["status"] == "failed"
    assert run["score"]["f1"] == run["score"]["precision"] == run["score"]["recall"] == 0.0
    assert not run["score"]["sensible"] and not any(run["score"]["detected"].values())
    row = report["summary"]["planners"]["llm"]
    assert row["failed"] == 1 and row["scored"] == 1 and row["f1"][0] == 0.0
    assert report["complete"] is True  # the model answered, badly


def test_nfr_ac28_recovered_transport_error_is_invisible(benchmark):
    golden, data_dir = benchmark
    inner = FlakyLLM(fail={0, 1})
    llm = PatientLLM(inner, waits=(1, 1, 1))
    name = next(iter(golden))
    report = plan_quality.run_suite({name: golden[name]}, data_dir, make_llm=lambda run: llm)
    run = next(r for r in report["runs"] if r["planner"] == "llm")
    assert run["status"] == "ok" and len(run["calls"]) == 1 and run["calls"][0]["valid"]
    assert llm.retries == 2 and "previous" not in inner.prompts[0]


def test_nfr_ac28_persistent_failure_is_not_run_and_excluded(benchmark):
    golden, data_dir = benchmark
    llm = PatientLLM(FlakyLLM(fail={0, 1}), waits=(1,))  # first dataset fails for good
    report = plan_quality.run_suite(golden, data_dir, make_llm=lambda run: llm)
    row = report["summary"]["planners"]["llm"]
    assert row["not_run"] == 1 and row["scored"] == len(golden) - 1 and row["failed"] == 0
    assert report["complete"] is False and not report["stopped_by_quota"]
    assert "Incomplete LLM run" in plan_quality.to_markdown(report)


def test_nfr_ac28_quota_stops_live_calls_and_a_rerun_resumes(benchmark, tmp_path):
    golden, data_dir = benchmark
    inner = FlakyLLM(fail=set(range(1, 99)), status=429)

    def make(client):
        return lambda run: CachingLLM(PatientLLM(client, waits=(1,)), tmp_path / "cache",
                                      run_tag=f"r{run}")

    report = plan_quality.run_suite(golden, data_dir, make_llm=make(inner), runs=2)
    assert inner.calls == 3  # one answer, then one 429 and its retry; nothing after that
    assert report["stopped_by_quota"] and report["complete"] is False
    planners = report["summary"]["planners"]
    assert planners["llm"]["scored"] == 1 and planners["llm"]["not_run"] == 2 * len(golden) - 1
    assert planners["rule_based"]["scored"] == len(golden)

    later = FlakyLLM(fail=set())
    again = plan_quality.run_suite(golden, data_dir, make_llm=make(later), runs=2)
    assert again["complete"] is True and later.calls == 2 * len(golden) - 1


def _run(planner, source, dataset, f1, columns=("x",), run=1):
    steps = [_step("impute", c) for c in columns]
    return {"planner": planner, "dataset": dataset, "source": source, "seed": 1, "run": run, "status": "ok",
            "error": None, "calls": [], "plan": steps,
            "score": {"f1": f1, "precision": f1, "strict_precision": f1, "recall": f1, "sensible": False,
                      "proposed": len(steps), "forbidden_hits": [], "noop_steps": 0, "detected": {}}}


def test_nfr_ac29_aggregation_averages_per_source_and_pairs_shared_datasets():
    runs = [_run("llm", "a", "a1", 1.0), _run("llm", "a", "a2", 0.0), _run("llm", "b", "b1", 0.9),
            _run("rule_based", "a", "a1", 0.5), _run("rule_based", "b", "b1", 0.4),
            _run("rule_based", "c", "c1", 0.0)]  # no llm result: not in the paired comparison
    out = plan_quality.aggregate(runs)
    assert out["planners"]["llm"]["f1"][0] == pytest.approx(0.7)  # (0.5 + 0.9) / 2, not 1.9 / 3
    pair = out["paired_f1"]["llm - rule_based"]
    assert pair["datasets"] == 2 and pair["sources"] == 2 and pair["wins"] == 2
    assert pair["f1_diff"][0] == pytest.approx(0.5)
    assert plan_quality.aggregate(runs) == out


def test_nfr_ac29_agreement_is_the_mean_jaccard_of_repeats():
    runs = [_run("llm", "a", "a1", 1.0, ("x", "y"), run=1), _run("llm", "a", "a1", 1.0, ("x",), run=2)]
    assert plan_quality.agreement(runs) == 0.5
    assert plan_quality.agreement(runs[:1]) is None


def test_nfr_ac40_agreement_basis_and_runs_per_dataset_are_reported():
    runs = [_run("llm", "a", "a1", 1.0, ("x", "y"), run=1), _run("llm", "a", "a1", 1.0, ("x",), run=2),
            _run("llm", "a", "a2", 1.0, run=1), _run("llm", "b", "b1", 1.0, run=1),
            _run("llm", "b", "b1", 1.0, run=2), _run("llm", "b", "b1", 1.0, run=3)]
    lost = {**_run("llm", "a", "a2", 0.0, run=2), "status": "not_run", "score": None}
    row = plan_quality.aggregate([*runs, lost])["planners"]["llm"]
    assert row["agreement"] == 0.75  # (0.5 + 1.0) / 2: a2 has one scored run and is left out
    assert row["agreement_datasets"] == 2
    assert row["runs_per_dataset"] == {"3": 1, "2": 1, "1": 1}

    report = {"model": "m", "ablation": None, "repeats": 3, "datasets": 3, "complete": False,
              "summary": plan_quality.aggregate([*runs, lost]), "runs": [*runs, lost]}
    md = plan_quality.to_markdown(report)
    assert "| Scored runs per dataset | 3×1, 2×1, 1×1 |" in md
    assert "| Agreement between repeats (Jaccard) | 0.75 (2 datasets) |" in md


class GateBreaker(RuleBasedLLM):
    """Plans like the rules, plus a step the Gate rejects (imputing the target)."""

    model = "gate-breaker"

    def __init__(self):
        self.prompts = []

    def generate_json(self, *, system, prompt):
        self.prompts.append(prompt)
        plan = json.loads(super().generate_json(system=system, prompt=prompt).text)
        plan["steps"].append({"op": "impute", "column": "label", "params": {"strategy": "mode"},
                              "rationale": "fill the target"})
        from app.llm.client import LLMResponse

        return LLMResponse(text=json.dumps(plan), model=self.model)


def test_nfr_ac37_ablations(benchmark):
    golden, data_dir = benchmark
    one = dict(list(golden.items())[:1])

    gated = plan_quality.run_suite(one, data_dir, make_llm=lambda run: GateBreaker())
    assert next(r for r in gated["runs"] if r["planner"] == "llm")["status"] == "failed"

    llm = GateBreaker()
    no_retry = plan_quality.run_suite(one, data_dir, make_llm=lambda run: llm, ablation="no_retry")
    assert len(llm.prompts) == 1 and no_retry["ablation"] == "no_retry"

    open_gate = plan_quality.run_suite(one, data_dir, make_llm=lambda run: GateBreaker(), ablation="no_gate")
    run = next(r for r in open_gate["runs"] if r["planner"] == "llm")
    assert run["status"] == "ok" and run["unsafe_steps"] >= 1
    assert open_gate["summary"]["planners"]["llm"]["unsafe_steps"] >= 1

    rows_llm = GateBreaker()
    rows = plan_quality.run_suite(one, data_dir, make_llm=lambda run: plan_quality.SampleRowsLLM(rows_llm),
                                  ablation="sample_rows")
    assert "SAMPLE_ROWS" in rows_llm.prompts[0] and plan_quality.SampleRowsLLM.marker in rows_llm.prompts[0]
    run = next(r for r in rows["runs"] if r["planner"] == "llm")
    assert run["leaks"] > 0 and rows["summary"]["planners"]["llm"]["prompt_leaks"] > 0

    for report in (gated, no_retry, open_gate, rows):
        for r in report["runs"]:
            if r["score"] is not None:
                assert {"clean", "fix_rate", "damage"} <= set(r["outcome_all"])
                assert {"clean", "fix_rate", "damage"} <= set(r["outcome_reviewed"])


def test_nfr_ac30_offline_suite_is_reproducible_and_written(benchmark, tmp_path):
    golden, data_dir = benchmark
    first = plan_quality.run_suite(golden, data_dir)
    assert first == plan_quality.run_suite(golden, data_dir)
    assert first["complete"] is None and set(first["summary"]["planners"]) == set(plan_quality.OFFLINE)
    json_path, md_path = plan_quality.write_results(first, tmp_path)
    assert json.loads(json_path.read_text(encoding="utf-8"))["datasets"] == len(golden)
    text = md_path.read_text(encoding="utf-8")
    assert "rule_based" in text and "fixed_recipe" in text and "not evidence about an LLM" in text


def test_nfr_ac53_neutral_names_reach_the_prompt_and_offline_scores_do_not_move(benchmark):
    golden, data_dir = benchmark
    seen = FlakyLLM(fail=())
    telling = plan_quality.run_suite(golden, data_dir)
    neutral = plan_quality.run_suite(golden, data_dir, make_llm=lambda run: seen, ablation="neutral_names")
    assert neutral["ablation"] == "neutral_names" and seen.prompts
    for prompt in seen.prompts:
        assert "field_a" in prompt and "field_c" in prompt
        assert not any(old in prompt for old in ("record_id", "export_batch", "label_copy"))
    for name in plan_quality.OFFLINE:
        assert neutral["summary"]["planners"][name] == telling["summary"]["planners"][name]
    assert "`field_a`" in plan_quality.to_markdown(neutral)
    assert "telling names" in plan_quality.to_markdown(telling)


def test_nfr_ac55_checked_run_flags_the_copy_and_the_recipe_uses_it_too(benchmark):
    golden, data_dir = benchmark
    seen = FlakyLLM(fail=())
    checked = plan_quality.run_suite(golden, data_dir, make_llm=lambda run: seen,
                                     ablation="neutral_names_checked")
    assert seen.prompts
    for prompt in seen.prompts:
        assert '"target_copies": [\n   "field_c"\n  ]' in prompt and "label_copy" not in prompt
    telling, planners = plan_quality.run_suite(golden, data_dir), checked["summary"]["planners"]
    assert planners["rule_based"] == telling["summary"]["planners"]["rule_based"]
    assert telling["summary"]["planners"]["fixed_recipe"]["detected"]["leak"]["rate"] == 0.0
    assert planners["fixed_recipe"]["detected"]["leak"]["rate"] == 1.0
    assert "copy check" in plan_quality.to_markdown(checked)


@pytest.mark.parametrize("ablation", [None, "neutral_names", "no_retry", "sample_rows"])
def test_nfr_ac55_other_runs_keep_the_profile_without_the_check(benchmark, ablation):
    golden, data_dir = benchmark
    seen = FlakyLLM(fail=())

    def make_llm(run):
        return plan_quality.SampleRowsLLM(seen) if ablation == "sample_rows" else seen

    plan_quality.run_suite(golden, data_dir, make_llm=make_llm, ablation=ablation)
    assert seen.prompts and not any("target_cop" in p or "identical" in p for p in seen.prompts)


def test_nfr_ac71_report_lists_tables_without_a_required_step(tmp_path):
    from eval import plan_quality as pq

    pd.DataFrame({"a": [1, 2, 3], "y": [0, 1, 0]}).to_csv(tmp_path / "t.csv", index=False)
    entry = {"target": "y", "expected": [], "acceptable": [], "forbidden": []}
    assert pq.run_suite({"t.csv": entry}, tmp_path)["no_required"] == ["t.csv"]
    entry = {**entry, "expected": [{"op": "drop_duplicates", "column": "*"}]}
    assert "no_required" not in pq.run_suite({"t.csv": entry}, tmp_path)  # benchmark reports stay equal
