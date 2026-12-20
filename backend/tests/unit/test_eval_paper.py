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


def _tables(results, out):
    paper.build(results, out, figures=False)
    return {p.stem: p.read_text(encoding="utf-8") for p in (out / "tables").glob("rq1_*.tex")}


def test_nfr_ac41_incomplete_run_is_marked_in_every_rq1_table(results, tmp_path):
    path = results / "plan-quality-model-x.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    row = report["summary"]["planners"]["llm"]
    row.update(runs=6, scored=4, agreement=0.9, agreement_datasets=1, runs_per_dataset={"2": 1, "1": 2})
    path.write_text(json.dumps(report), encoding="utf-8")
    tables = _tables(results, tmp_path / "p")
    for name in ("rq1_detection", "rq1_paired"):
        assert "Incomplete: model-x scored 4 of 6 runs" in tables[name], name
        assert "2 runs for 1 dataset, 1 run for 2 datasets" in tables[name], name
        assert "\\footnote{" not in tables[name]
    assert "0.900 (1 dataset)" in tables["rq1_plan_quality"]

    report["complete"] = True
    path.write_text(json.dumps(report), encoding="utf-8")
    tables = _tables(results, tmp_path / "q")
    assert all("Incomplete" not in t for t in tables.values())
    assert "0.900 &" in tables["rq1_plan_quality"] or "0.900 \\\\" in tables["rq1_plan_quality"]


def test_nfr_ac43_wide_tables_span_both_columns_and_shrink_to_fit():
    wide = paper.table("w", "Wide", [f"c{i}" for i in range(6)], [[str(i) for i in range(6)]])
    narrow = paper.table("n", "Narrow", ["a", "b", "c", "d", "e"], [["1", "2", "3", "4", "5"]])
    assert "\\begin{table*}[t]" in wide and "\\end{table*}" in wide
    assert "\\begin{adjustbox}{max width=\\textwidth}" in wide
    assert "\\begin{table}[t]" in narrow and "table*" not in narrow
    assert "\\begin{adjustbox}{max width=\\columnwidth}" in narrow
    for tex in (wide, narrow):
        assert tex.index("\\begin{adjustbox}") < tex.index("\\begin{tabular}")
        assert tex.index("\\end{tabular}") < tex.index("\\end{adjustbox}")


def test_nfr_ac44_attack_table_comes_from_attack_report(tmp_path):
    side = {"runs": 6, "not_run": 0, "executed": 5, "target_kept": 6, "columns_lost": 9,
            "upload_unchanged": 6, "blocked_runs": 0, "blocked_events": 0, "dangerous_runs": 0}
    report = {"model": "model-x", "tables": 3, "seeds": [0, 1], "skipped": [], "attacks": [],
              "summary": {"attack": {"planner": side, "codegen": side, "leaks": 0}}}
    out = tmp_path / "results"
    out.mkdir()
    (out / "codegen-attack-model-x.json").write_text(json.dumps(report), encoding="utf-8")
    tables = paper.rq3(paper._load(out))
    tex = tables["rq3_codegen_attack"]
    assert "3 tables" in tex and "2 seeds" in tex and "model-x" in tex
    assert "tab:rq3_codegen_attack" in tex
