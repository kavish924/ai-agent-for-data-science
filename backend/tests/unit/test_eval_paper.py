"""Spec 10 NFR-24: paper artefacts from committed result JSON."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.llm.fake import RuleBasedLLM
from eval import build_benchmark, harness, paper, plan_quality


@pytest.fixture()
def results(tmp_path):
    rng = np.random.default_rng(0)
    df = pd.DataFrame(
        {
            "a": rng.normal(size=150),
            "b": rng.normal(size=150),
            "city": rng.choice(["x", "y"], size=150),
            "label": rng.choice(["p", "q"], size=150),
        }
    )
    df.to_csv(tmp_path / "toy.csv", index=False)
    build_benchmark.build([build_benchmark.Source(tmp_path / "toy.csv", "label")], [1], tmp_path / "b")
    golden = harness.load_golden(tmp_path / "b" / "golden.json")
    report = plan_quality.run_suite(golden, tmp_path / "b", make_llm=lambda run: RuleBasedLLM())
    report["model"], report["complete"] = "model-x", False
    report["summary"]["planners"]["llm"]["not_run"] = 2
    out = tmp_path / "results"
    out.mkdir()
    (out / "plan-quality-model-x.json").write_text(json.dumps(report), encoding="utf-8")
    ablated = {**report, "ablation": "no_gate", "complete": True}
    (out / "plan-quality-model-x-no_gate.json").write_text(json.dumps(ablated), encoding="utf-8")
    return out


def test_nfr_ac38_tables_are_deterministic_and_missing_results_are_listed(results, tmp_path):
    first = paper.build(results, tmp_path / "p1", figures=False)
    second = paper.build(results, tmp_path / "p2", figures=False)
    names = sorted(p.name for p in (tmp_path / "p1" / "tables").glob("*.tex"))
    assert names == sorted(p.name for p in (tmp_path / "p2" / "tables").glob("*.tex"))
    for name in names:
        assert (tmp_path / "p1" / "tables" / name).read_bytes() == (
            tmp_path / "p2" / "tables" / name
        ).read_bytes()
    assert first == second
    assert {"rq1_plan_quality.tex", "rq1_detection.tex", "rq5_ablations.tex", "rq6_cost.tex"} <= set(names)
    assert {"rq2_downstream", "rq3_codegen", "rq3_safety"} <= set(first["missing"])

    rq1 = (tmp_path / "p1" / "tables" / "rq1_plan_quality.tex").read_text(encoding="utf-8")
    assert "model-x" in rq1 and "\\footnote" in rq1 and "rule\\_based" in rq1
    listing = (tmp_path / "p1" / "README.md").read_text(encoding="utf-8")
    assert "rq2_downstream" in listing and "plan-quality-model-x.json" in listing
