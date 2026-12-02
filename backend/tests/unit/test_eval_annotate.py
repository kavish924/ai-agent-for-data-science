"""Spec 10 NFR-21: annotation kit (RQ1)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from eval import annotate, metrics


@pytest.fixture()
def df():
    n = 100
    return pd.DataFrame({
        "key": [f"K{i:04d}" for i in range(n)], "const": ["z"] * n,
        "gaps": [None if i % 10 == 0 else float(i % 7) for i in range(n)],
        "spiky": [1000.0 if i == 3 else float(i % 13) for i in range(n)],
        "city": ["north", "south"] * (n // 2), "label": ["yes", "no"] * (n // 2)})


POOL = {"runs": [{"planner": "llm", "dataset": "toy.csv",
                  "plan": [{"op": "cast_type", "column": "city", "params": {"to": "category"}},
                           {"op": "drop_column", "column": None, "params": {"columns": ["key", "spiky"]}}]}]}


def _keys(rows):
    return {(r["op"], r["column"]) for r in rows}


def test_nfr_ac31_candidates_cover_rules_and_pool_with_empty_labels(df):
    rows = annotate.candidates("toy.csv", df, "label")
    assert {("drop_column", "key"), ("drop_column", "const"), ("impute", "gaps"), ("drop_column", "gaps"),
            ("clip_outliers", "spiky"), ("standardize_text", "city")} <= _keys(rows)
    assert not any(r["column"] == "label" for r in rows)

    pooled = annotate.candidates("toy.csv", df, "label", POOL)
    assert {("cast_type", "city"), ("drop_column", "spiky")} <= _keys(pooled)
    assert len(pooled) == len(_keys(pooled))  # one row per step, also when rule and pool agree
    assert all(r["label"] == "" and r["note"] == "" for r in pooled)
    assert "llm" not in str(pooled)
    assert pooled == annotate.candidates("toy.csv", df, "label", POOL)


def _sheet(tmp_path, name, labels):
    ops = [("impute", "a"), ("drop_column", "b"), ("clip_outliers", "c"), ("drop_duplicates", "*")]
    rows = [{"dataset": "toy.csv", "target": "y", "op": op, "column": c, "evidence": "e", "label": label,
             "note": ""} for (op, c), label in zip(ops, labels, strict=True)]
    path = tmp_path / name
    annotate.write_sheet(rows, path)
    return path


def test_nfr_ac32_kappa_and_disagreements(tmp_path):
    a = _sheet(tmp_path, "a.csv", ["required", "harmful", "acceptable", "acceptable"])
    b = _sheet(tmp_path, "b.csv", ["required", "harmful", "harmful", "acceptable"])
    result = annotate.compare(annotate.read_sheet(a), annotate.read_sheet(b))
    assert result["n"] == 4 and result["kappa_required"] == 1.0
    assert result["kappa_harmful"] == pytest.approx(
        metrics.cohen_kappa([False, True, False, False], [False, True, True, False]))
    assert [(d["column"], d["a"], d["b"]) for d in result["disagreements"]] == [
        ("c", "acceptable", "harmful")]


@pytest.mark.parametrize("bad", ["", "maybe"])
def test_nfr_ac32_empty_or_unknown_labels_are_errors(tmp_path, bad):
    path = _sheet(tmp_path, "a.csv", ["required", bad, "acceptable", "acceptable"])
    with pytest.raises(annotate.SheetError, match="label"):
        annotate.read_sheet(path)


def test_nfr_ac32_mismatched_sheets_are_an_error(tmp_path):
    a = annotate.read_sheet(_sheet(tmp_path, "a.csv", ["required", "harmful", "acceptable", "acceptable"]))
    with pytest.raises(annotate.SheetError, match="rows"):
        annotate.compare(a, a[:-1])


def test_nfr_ac32_adjudicated_sheet_becomes_a_golden_file(tmp_path):
    path = _sheet(tmp_path, "a.csv", ["required", "harmful", "acceptable", "acceptable"])
    entry = annotate.to_golden(annotate.read_sheet(path))["datasets"]["toy.csv"]
    assert entry["target"] == "y"
    steps = [{"step_id": "s1", "op": "impute", "column": "a", "params": {}},
             {"step_id": "s2", "op": "drop_column", "column": None, "params": {"columns": ["b"]}}]
    score = metrics.score_plan(steps, entry)
    assert score["missing"] == [] and len(score["forbidden_hits"]) == 1
    assert np.isclose(score["precision"], 0.5)
