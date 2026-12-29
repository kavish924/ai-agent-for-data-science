"""Spec 10 NFR-21: pooling the steps of several planners, and the label check (AC-67, AC-68)."""

from __future__ import annotations

import csv
import json
import re
from itertools import permutations

import pandas as pd
import pytest

from eval import annotate, build_benchmark


@pytest.fixture()
def kit(tmp_path, monkeypatch):
    """Two invented tables instead of the fetched ones; returns the output folder."""
    n = 40
    frames = {
        "shop.csv": pd.DataFrame({"price": [float(i % 9) for i in range(n)], "town": ["Ash", "Elm"] * 20,
                                  "sold": ["yes", "no"] * 20}),
        "boats.csv": pd.DataFrame({"length": [float(i % 7) for i in range(n)],
                                   "crew": [i % 4 for i in range(n)], "fast": [0, 1] * 20})}
    sources = []
    for name, target in (("shop.csv", "sold"), ("boats.csv", "fast")):
        frames[name].to_csv(tmp_path / name, index=False)
        sources.append(build_benchmark.Source(tmp_path / name, target))
    monkeypatch.setattr(build_benchmark, "manifest_sources", lambda *_: sources)
    return tmp_path / "kit"


def _step(op, column=None, **params):
    return {"step_id": "s1", "op": op, "column": column, "params": params}


def _run(planner, dataset, *plan, status="ok"):
    return {"planner": planner, "dataset": dataset, "status": status, "plan": list(plan)}


REPORTS = {
    "alpha": {"model": "alpha-model", "runs": [
        _run("fixed_recipe", "shop.csv", _step("clip_outliers", "price")),
        _run("rule_based", "boats.csv", _step("cast_type", "crew", to="category")),
        _run("llm", "shop.csv", _step("drop_column", columns=["price", "town"]))]},
    "beta": {"model": "beta-model", "runs": [
        _run("llm", "shop.csv", _step("impute", "price", strategy="mean"), _step("clip_outliers", "price")),
        _run("llm", "boats.csv", _step("cast_type", "crew", to="str"))]},
    "gamma": {"model": "gamma-model", "runs": [
        _run("llm", "boats.csv", _step("clip_outliers", "length"), _step("drop_duplicates"))]},
}
POOLED = {("shop.csv", "clip_outliers", "price"), ("shop.csv", "drop_column", "price"),
          ("shop.csv", "drop_column", "town"), ("shop.csv", "impute", "price"),
          ("boats.csv", "cast_type", "crew"), ("boats.csv", "clip_outliers", "length")}


@pytest.fixture()
def reports(tmp_path):
    paths = {}
    for name, report in REPORTS.items():
        paths[name] = tmp_path / f"natural-plans-{name}.json"
        paths[name].write_text(json.dumps(report), encoding="utf-8")
    return paths


def _make(out, *pool):
    return annotate.main(["make", "--out", str(out), *(["--pool", *map(str, pool)] if pool else [])])


def _rows(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _keys(rows):
    return [(r["dataset"], r["op"], r["column"]) for r in rows]


def test_nfr_ac67_pools_every_planner_of_every_report_once_without_naming_it(kit, reports):
    assert _make(kit, *reports.values()) == 0
    rows = _rows(kit / "sheet-blank.csv")
    assert set(_keys(rows)) >= POOLED
    assert len(rows) == len(set(_keys(rows)))
    assert all(r["label"] == "" and r["note"] == "" for r in rows)
    text = (kit / "sheet-blank.csv").read_text(encoding="utf-8-sig")
    assert not re.search("fixed_recipe|rule_based|llm|alpha|beta|gamma", text)


def test_nfr_ac67_same_bytes_in_any_order_of_reports(kit, reports, tmp_path):
    sheets = set()
    for i, order in enumerate(permutations(reports.values())):
        out = tmp_path / f"order{i}"
        assert _make(out, *order) == 0
        sheets.add((out / "sheet-blank.csv").read_bytes())
    assert len(sheets) == 1


def test_nfr_ac67_rows_already_in_the_sheet_stay_as_they_are(kit, reports):
    assert _make(kit, reports["alpha"]) == 0
    path = kit / "sheet-blank.csv"
    old = _rows(path)
    old[1]["evidence"] = "text from an older profile"
    old.append({**old[0], "dataset": "not_fetched.csv", "evidence": "a table that is not on this machine"})
    annotate.write_sheet(old, path)

    assert _make(kit, reports["beta"], reports["gamma"]) == 0
    new = _rows(path)
    assert all(r in new for r in old)
    assert len(new) > len(old) and len(new) == len(set(_keys(new)))
    assert "not_fetched.csv" in json.loads((kit / "golden-unlabelled.json").read_text())["datasets"]

    before = path.read_bytes()
    assert _make(kit, *reports.values()) == 0  # nothing new: nothing changes
    assert path.read_bytes() == before


def test_nfr_ac67_never_overwrites_labels_people_typed_into_the_blank_sheet(kit, reports, capsys):
    assert _make(kit) == 0
    path = kit / "sheet-blank.csv"
    rows = _rows(path)
    rows[0]["label"] = "harmful"
    annotate.write_sheet(rows, path)
    before = path.read_bytes()
    assert _make(kit, reports["alpha"]) == 2
    assert path.read_bytes() == before and "label" in capsys.readouterr().out


@pytest.mark.parametrize("report", [
    {"model": "m", "summary": {}},
    {"model": "m", "runs": []},
    {"model": "m", "runs": [{"planner": "llm", "dataset": "shop.csv", "status": "ok"}]},
    {"model": "m", "runs": [_run("llm", "shop.csv")]},
    [1, 2],
])
def test_nfr_ac67_a_report_without_stored_plans_fails(kit, reports, tmp_path, capsys, report):
    bad = tmp_path / "old-report.json"
    bad.write_text(json.dumps(report), encoding="utf-8")
    assert _make(kit, reports["alpha"], bad) == 2
    out = capsys.readouterr().out
    assert "old-report.json" in out and "no stored plans" in out
    assert not (kit / "sheet-blank.csv").exists()


@pytest.mark.parametrize(("run", "message"), [
    (_run("llm", "shop__s1.csv", _step("impute", "price", strategy="mean")), "shop__s1.csv"),
    (_run("llm", "shop.csv", _step("clip_outliers", "ghost")), "ghost"),
])
def test_nfr_ac67_a_step_that_cannot_be_listed_is_an_error_not_a_silent_gap(kit, tmp_path, capsys, run,
                                                                          message):
    bad = tmp_path / "other.json"
    bad.write_text(json.dumps({"runs": [run]}), encoding="utf-8")
    assert _make(kit, bad) == 2
    assert message in capsys.readouterr().out


def test_nfr_ac67_warns_when_a_report_has_runs_without_an_answer(kit, tmp_path, capsys):
    path = tmp_path / "partial.json"
    path.write_text(json.dumps({"runs": [*REPORTS["beta"]["runs"],
                                         _run("llm", "boats.csv", status="not_run")]}), encoding="utf-8")
    assert _make(kit, path) == 0
    assert "partial.json: 1 run(s) got no answer" in capsys.readouterr().out


def _labelled(path, labels):
    annotate.write_sheet([{"dataset": d, "target": "y", "op": "impute", "column": f"c{i}", "evidence": "e",
                           "label": label, "note": ""} for i, (d, label) in enumerate(labels)], path)


def test_nfr_ac68_check_counts_missing_and_unknown_labels_per_table(tmp_path, capsys):
    path = tmp_path / "annotator_a.csv"
    _labelled(path, [("shop.csv", "required"), ("shop.csv", ""), ("shop.csv", "maybe"), ("shop.csv", " "),
                     ("boats.csv", " Harmful ")])
    before = path.read_bytes()
    assert annotate.main(["check", str(path)]) == 1
    out = capsys.readouterr().out
    assert re.search(r"^shop\.csv: 2 missing, 1 unknown, 4 rows$", out, re.M)
    assert re.search(r"^boats\.csv: 0 missing, 0 unknown, 1 row$", out, re.M)
    assert re.search(r"^total: 2 missing, 1 unknown, 5 rows$", out, re.M)
    assert not re.search("required|acceptable|harmful", out, re.I)  # it never proposes a label
    assert path.read_bytes() == before


def test_nfr_ac68_check_passes_a_complete_sheet(tmp_path):
    path = tmp_path / "annotator_a.csv"
    _labelled(path, [("shop.csv", "required"), ("boats.csv", "HARMFUL"), ("boats.csv", "acceptable")])
    assert annotate.main(["check", str(path)]) == 0


@pytest.mark.parametrize("content", [
    "", "dataset,target,op,column,evidence,label,note\n",
    "dataset;target;op;column;evidence;label;note\nshop.csv;y;impute;a;e;required;\n",
    "dataset,target,op,column,evidence,label,note\nshop.csv,y,impute,a,caf\xe9,required,\n"])
def test_nfr_ac68_check_fails_on_an_empty_or_damaged_sheet(tmp_path, capsys, content):
    path = tmp_path / "annotator_a.csv"
    path.write_bytes(content.encode("cp1252"))
    assert annotate.main(["check", str(path)]) != 0
    assert "annotator_a.csv" in capsys.readouterr().out
