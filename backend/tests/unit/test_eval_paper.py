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
    assert "model-x" in rq1 and "* incomplete:" in rq1 and "rule\\_based" in rq1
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
    asked = paper.table("a", "Asked", ["a", "b"], [["1", "2"]], wide=True)  # five columns, but long cells
    assert "\\begin{table*}[t]" in asked and "max width=\\textwidth" in asked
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


def _arm(test, status="ok"):
    ok = status == "ok"
    return {"status": status, "cv": 0.9 if ok else None, "test": test if ok else None,
            "optimism": round(0.9 - test, 4) if ok else None}


def _downstream(model, agents):
    """One classification source per agent arm; raw scores 0.4, clean/golden 0.8, baseline 0.5."""
    runs = [{"source": f"s{i}", "seed": 1, "scenario": "full", "problem": "classification",
             "arms": {"clean": _arm(0.8), "raw": _arm(0.4), "baseline": _arm(0.5), "agent": a,
                      "agent_reviewed": a, "golden": _arm(0.8)}} for i, a in enumerate(agents)]
    return {"planner": model, "runs": runs, "summary": {}}


def _rows(tex, label):
    return [line for line in tex.splitlines() if f"& {label} &" in line]


def test_nfr_ac51_failed_downstream_runs_count_as_raw():
    data = {"downstream-live.json": _downstream("model-x", [_arm(0.8), _arm(0.8)]),
            "downstream-live-y.json": _downstream("model-y", [_arm(0.8), _arm(0, "failed")]),
            "downstream-live-z.json": _downstream("model-z", [_arm(0.8), _arm(0, "not_run")])}
    tex = paper.rq2(data)["rq2_downstream"]
    assert len(_rows(tex, "raw")) == len(_rows(tex, "baseline")) == 1
    (x,), (y,), (z,) = (_rows(tex, f"agent, model-{m}") for m in "xyz")
    assert "0.400 [0.400, 0.400]" in x and x.rstrip().endswith("& 0 \\\\")
    assert "& 0.600 & 0.200 [" in y and "1/1/0" in y and y.rstrip().endswith("& 1 \\\\")
    assert "0.400 [0.400, 0.400]" in z and "1/0/0" in z and "model-z: 1" in tex
    assert _rows(tex, "agent reviewed, model-y")

    data["downstream-live-y.json"]["runs"][0]["arms"]["baseline"]["test"] = 0.51
    with pytest.raises(ValueError, match="model-y"):
        paper.rq2(data)


def _codegen(model, fix, ran):
    arm = {"runs": 2, "scored": 2, "clean": [0, 0, 0], "fix_rate": [fix, fix, fix], "damaged": 0.5,
           "runs_target_dropped": 1, "runs_target_values_changed": 1, "runs_rows_lost": 1,
           "runs_forbidden_dropped": 0}
    runs = [{"status": "ok", "outcome_all": {"executed": True}, "outcome_reviewed": {"executed": True}}] * 2
    return {"model": model, "planner_runs": runs,
            "summary": {"planner_all": arm, "planner_reviewed": arm, "codegen": arm,
                        "codegen_status": {"ok": ran, "failed": 2 - ran, "not_run": 0},
                        "codegen_blocked_runs": 0, "codegen_dangerous_runs": 0}}


def test_nfr_ac52_codegen_table_has_every_model_and_the_scores_before_the_repair(tmp_path):
    (tmp_path / "before-repair").mkdir()
    for name, report in {"codegen-x": _codegen("model-x", 0.7, 2), "codegen-y": _codegen("model-y", 0.6, 2),
                         "before-repair/codegen-y": _codegen("model-y", 0.3, 1)}.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(report), encoding="utf-8")
    tables = paper.rq3(paper._load(tmp_path))
    assert list(tables) == ["rq3_codegen"]
    tex = tables["rq3_codegen"]
    lines = {line.split(" & ")[0]: line for line in tex.splitlines() if " & " in line}
    assert "& 2/2 &" in lines["model-x: code agent"] and "0.700" in lines["model-x: code agent"]
    assert "& 1/2 &" in lines["model-y: code agent, before repair"]
    assert "0.300" in lines["model-y: code agent, before repair"] and "0.600" in lines["model-y: code agent"]
    assert "model-x: code agent, before repair" not in lines
    assert "& 2 &" in lines["model-x: planner, reviewed"]  # target dropped or changed


def _named(run, dataset, f1, leak, planner="llm", status="ok"):
    return {"planner": planner, "dataset": dataset, "source": dataset, "run": run, "status": status,
            "score": None if status == "not_run" else
            {"f1": f1, "detected": {"id_column": False, "constant": True, "leak": leak}}}


def test_nfr_ac54_neutral_names_table_pairs_run_one_and_stays_out_of_the_others():
    base = {"model": "model-x", "ablation": None, "complete": True, "summary": {}, "runs": [
        _named(1, "a", 0.8, True), _named(1, "b", 0.6, True), _named(2, "a", 0.0, False),
        _named(1, "c", 0.1, False), _named(1, "a", 0.0, False, planner="rule_based")]}
    neutral = {**base, "ablation": "neutral_names", "runs": [
        _named(1, "a", 0.5, False), _named(1, "b", 0.5, True), _named(1, "c", 0, False, status="not_run")]}
    data = {"plan-quality-x.json": base, "plan-quality-x-neutral_names.json": neutral}
    tex = paper.rq1_names(data)["rq1_names"]
    (telling, plain) = [line for line in tex.splitlines() if line.startswith("model-x")]
    assert "0.700" in telling and "100.0\\%" in telling
    assert "0.500" in plain and "50.0\\%" in plain and "-0.200 [-0.300, -0.100]" in plain and "& 2 " in plain
    assert paper.rq1_names({"plan-quality-x.json": base}) == {}
    assert paper.rq5(data) == {}
    assert [n for n, _ in paper._plan_reports(data)] == ["plan-quality-x.json"]


def test_nfr_ac54_names_table_gives_the_same_interval_as_the_report():
    values = {"s3": 0.9, "s1": 0.2, "s2": 0.55, "s4": 0.7}
    runs = [_named(1, name, f1, True) for name, f1 in values.items()]
    expected = plan_quality._ci([(r["source"], r["score"]["f1"]) for r in runs])
    assert paper._source_ci(runs, lambda r: r["score"]["f1"]) == expected


def test_nfr_ac56_names_table_has_a_row_with_the_copy_check():
    base = {"model": "model-x", "ablation": None, "complete": True, "summary": {}, "runs": [
        _named(1, "a", 0.8, True), _named(1, "b", 0.6, True)]}
    neutral = {**base, "ablation": "neutral_names",
               "runs": [_named(1, "a", 0.5, False), _named(1, "b", 0.5, False)]}
    checked = {**base, "ablation": "neutral_names_checked",
               "runs": [_named(1, "a", 0.9, True), _named(1, "b", 0.7, True)]}
    data = {"plan-quality-x.json": base, "plan-quality-x-neutral_names.json": neutral,
            "plan-quality-x-neutral_names_checked.json": checked}
    rows = [line for line in paper.rq1_names(data)["rq1_names"].splitlines() if line.startswith("model-x")]
    assert [r.split(" &")[0] for r in rows] == ["model-x: telling names", "model-x: neutral names",
                                              "model-x: neutral names, copy check"]
    assert "0.800" in rows[2] and "0.100 [0.100, 0.100]" in rows[2]
    assert paper.rq5(data) == {} and [n for n, _ in paper._plan_reports(data)] == ["plan-quality-x.json"]


def test_nfr_ac61_short_downstream_table_repeats_the_full_one():
    data = {"downstream-live.json": paper._load(paper.RESULTS)["downstream-live.json"]}
    tables = paper.rq2(data)
    cells = [[c.strip(" \\") for c in line.split(" & ")] for line in tables["rq2_downstream"].splitlines()]
    full = {(r[0], r[1], r[2]): r[5] for r in cells if len(r) == 8}
    short = tables["rq2_summary"]
    assert "\\begin{table*}[t]" in short and "reviewed" not in short
    rows = [[c.strip(" \\") for c in line.split(" & ")] for line in short.splitlines() if " & " in line][1:]
    assert [r[0] for r in rows] == ["clean", "baseline", "golden", "agent, gemini-3.5-flash-lite"]
    order = [("full", "classification"), ("no\\_leak", "classification"),
             ("full", "regression"), ("no\\_leak", "regression")]
    for row in rows:
        assert row[1:-1] == [full[(s, t, row[0])] for s, t in order]
    assert [r[-1] for r in rows] == ["0", "0", "0", "1"]


def _with_ablations():
    """The committed results plus copies marked as ablations and natural data."""
    data = {n: r for n, r in paper._load(paper.RESULTS).items() if not r.get("ablation")
            and n.startswith(("plan-quality", "downstream", "codegen", "safety"))}
    extra = {}
    qwen = "-qwen2.5-14b-instruct-q4_K_M"
    for a in ("neutral_names", "neutral_names_checked"):
        extra[f"downstream-live{qwen}-{a}.json"] = {**data[f"downstream-live{qwen}.json"], "ablation": a}
        extra[f"codegen{qwen}-{a}.json"] = {**data[f"codegen{qwen}.json"], "ablation": a}
    extra[f"natural-plan-quality{qwen}.json"] = data[f"plan-quality{qwen}.json"]
    return data, extra


def test_nfr_ac69_main_tables_ignore_ablations_and_natural_data():
    data, extra = _with_ablations()
    for fn in (paper.rq1, paper.rq2, paper.rq3, paper.rq6):
        before, after = fn(data), fn({**extra, **data})
        before.pop("rq2_summary", None), after.pop("rq2_summary", None)  # AC-72
        assert before and before == after


def test_nfr_ac69_neutral_names_have_their_own_tables():
    data, extra = _with_ablations()
    assert paper.rq2_names(data) == paper.rq3_names(data) == {}
    both = {**data, **extra}
    rq2 = paper.rq2_names(both)["rq2_names"]
    full = paper.rq2(data)["rq2_downstream"]
    for label in ("telling names", "neutral names", "neutral names, copy check"):
        assert f"qwen2.5:14b: {label} &" in rq2
    assert "0.293 [0.212, 0.384]" in rq2 and "0.293 [0.212, 0.384]" in full
    assert "fixed recipe" in rq2 and "gemini" not in rq2
    rq3 = paper.rq3_names(both)["rq3_names"]
    assert "code agent" in rq3 and "77.2\\%" in rq3 and "gemini" not in rq3 and "llama" not in rq3
    assert {"rq2_names", "rq3_names"} <= set(paper.SECTIONS)


def _natural(model, f1s, no_required=()):
    runs = [{"planner": p, "dataset": d, "source": d, "status": "ok", "score": {
        "precision": f, "recall": f, "f1": f, "proposed": 4, "forbidden_hits": [{}] if p == "llm" else []}}
        for p, values in f1s.items() for d, f in zip("abc", values, strict=True)]
    return {"model": model, "no_required": list(no_required), "runs": runs, "summary": {}}


def test_nfr_ac71_natural_table_leaves_tables_without_a_required_step_out_of_f1():
    data = {f"natural-{m}.json": _natural(m, {"rule_based": (.2, .2, 1.0), "fixed_recipe": (.5, .5, 1.0),
                                              "llm": (.4, .6, 1.0)}, ["c"]) for m in ("m1", "m2")}
    text = paper.natural(data)["natural"]
    assert text.count("fixed recipe &") == text.count("rules &") == 1
    assert "m1 & 3 & 0 & 0.500 [" in text and "m2 & 3 & 0 & 0.500 [" in text
    assert "25.0\\%" in text and "2 of 3 tables" in text
    assert paper.natural({}) == {}


def test_nfr_ac69_outside_tools_table_puts_all_cleaners_on_the_same_injections():
    fixed = {"duplicates": True, "missing": True, "leak": False, "constant": False}
    judged = {"fixed": fixed, "fix_rate": 0.5, "damaged": False, "clean": False}
    ext = {"name": "autoclean", "setting": "cleaning", "tool": {"tool": "py-AutoClean", "version": "1.1.3"},
           "limit_s": 600.0, "summary": {"claims": ["duplicates", "missing"], "failures": 1, "runs": 2},
           "runs": [{"source": s, "status": st, "outcome": judged}
                    for s, st in (("a", "ok"), ("b", "crashed"))]}
    plan = {"model": "m1", "runs": [{"planner": "fixed_recipe", "source": s, "status": "ok", "run": 1,
                                    "outcome_all": judged} for s in "ab"], "summary": {"planners": {}}}
    code = {"model": "m1", "summary": {}, "planner_runs": [
        {"source": "a", "status": "ok", "outcome_reviewed": judged}],
        "codegen_runs": [{"source": "a", "status": "failed", "outcome": {**judged, "fix_rate": 0.0,
                          "fixed": dict.fromkeys(fixed, False)}}]}
    text = paper.outside_tools({"external-autoclean.json": ext, "plan-quality-m1.json": plan,
                                "codegen-m1.json": code})["outside_tools"]
    assert "AutoClean" in text and "fixed recipe" in text and "m1: code agent" in text
    assert "0.500 [0.500, 0.500] & 1.000 [1.000, 1.000]" in text and "1/2" in text
    assert paper.outside_tools({"plan-quality-m1.json": plan}) == {}
    assert {"outside_tools", "natural"} <= set(paper.SECTIONS)


def test_nfr_ac72_short_downstream_table_shows_the_neutral_names():
    data, extra = _with_ablations()
    plain, both = paper.rq2(data)["rq2_summary"], {**data, **extra}
    short, full = paper.rq2(both)["rq2_summary"], paper.rq2_names(both)["rq2_names"]
    old = [line for line in plain.splitlines() if " & " in line]
    new = [line for line in short.splitlines() if " & " in line]
    assert [line for line in new if line in old] == old
    added = [line.split(" & ") for line in new if line not in old]
    assert [r[0] for r in added] == ["baseline, copy check", "agent, qwen2.5:14b, neutral names",
                                     "agent, qwen2.5:14b, neutral names, copy check"]
    for row, start in zip(added, ("qwen2.5:14b: neutral names, copy check & fixed recipe &",
                                  "qwen2.5:14b: neutral names & plan &",
                                  "qwen2.5:14b: neutral names, copy check & plan &"), strict=True):
        line = next(x for x in full.splitlines() if x.startswith(start))
        assert " & ".join(row[1:5]) in line


def test_nfr_ac73_output_check_rejects_code_that_lost_rows_or_the_target():
    def outcome(fix, **damage):
        d = {"target_dropped": False, "target_values_changed": 0, "rows_lost": 0,
             "forbidden_dropped": [], **damage}
        return {"fix_rate": fix, "damage": d, "damaged": any(d.values())}

    code = [outcome(1.0), outcome(0.8, rows_lost=3), outcome(0.8, target_values_changed=2),
            outcome(0.5, forbidden_dropped=["age"])]
    report = {"model": "m", "codegen_runs": [{"source": f"s{i}", "status": "ok", "outcome": o}
                                             for i, o in enumerate(code)],
              "planner_runs": [{"source": f"s{i}", "status": "ok", "outcome_all": outcome(0.5)}
                               for i in range(4)]}
    lines = paper.output_check({"codegen-m.json": report})["rq3_output_check"].splitlines()
    rows = [[c.strip(" \\") for c in line.split(" & ")] for line in lines if " & " in line]
    assert [r[1] for r in rows[1:]] == ["plan, all steps", "code agent", "code agent, output check"]
    assert [r[2] for r in rows[1:]] == ["--", "--", "2/4"]
    assert [r[3][:5] for r in rows[1:]] == ["0.500", "0.775", "0.375"]
    assert [r[4] for r in rows[1:]] == ["0.0\\%", "75.0\\%", "25.0\\%"]
    assert "rq3_output_check" in paper.SECTIONS


def test_nfr_ac82_output_check_table_adds_the_run_with_new_attempts():
    data, _ = _with_ablations()
    plain = paper.output_check(data)["rq3_output_check"]
    base = data["codegen-qwen2.5-14b-instruct-q4_K_M.json"]
    fix = {r["dataset"]: r["outcome_all"]["fix_rate"] for r in base["planner_runs"]}
    runs = [{**r, "status": "ok" if i else "failed",
             "outcome": {**r["outcome"], "fix_rate": fix[r["dataset"]] - 0.1, "damaged": False}}
            for i, r in enumerate(base["codegen_runs"])]
    later = {"model": base["model"], "ablation": "output_check", "codegen_runs": runs, "planner_runs": [],
             "summary": {}}
    both = {**data, "codegen-qwen2.5-14b-instruct-q4_K_M-output_check.json": later}
    text = paper.output_check(both)["rq3_output_check"]
    old, new = ([x for x in t.splitlines() if " & " in x] for t in (plain, text))
    (added,) = [x for x in new if x not in old]
    assert [x for x in new if x in old] == old
    assert "check and new attempts & 1/57" in added and added.endswith("0.0\\% \\\\")
    assert new[new.index(added) - 1].startswith("qwen2.5:14b & code agent, output check")
    assert "qwen2.5:14b +0.100 [+0.100, +0.100]" in text and "fixed later" in text
    for fn in (paper.rq3, paper.rq3_names, paper.outside_tools, paper.rq6):
        assert fn(both) == fn(data)


def test_nfr_ac69_a_plan_the_executor_aborted_is_a_failed_run():
    judged = {"fixed": {"missing": False}, "fix_rate": 0.0, "damaged": False}
    ext = {"name": "autoclean", "limit_s": 600.0, "summary": {"claims": ["missing"]},
           "runs": [{"source": "a", "status": "ok", "outcome": judged}]}
    code = {"model": "m1", "summary": {}, "codegen_runs": [], "planner_runs": [
        {"source": s, "status": status, "outcome_reviewed": {**judged, "executed": ran}}
        for s, status, ran in (("a", "ok", True), ("b", "ok", False), ("c", "failed", False))]}
    text = paper.outside_tools({"external-autoclean.json": ext, "codegen-m1.json": code})["outside_tools"]
    assert next(line for line in text.splitlines() if "reviewed" in line).endswith("2/3 \\\\")


def test_nfr_ac80_table_shows_the_later_variant_with_its_sign_test():
    def report(variant, shares):
        runs = [{"planner": "llm", "variant": variant, "dataset": f"t{i}", "status": "ok",
                 "score": {"documented_removed": s}} for i, s in enumerate(shares)]
        return {"model": "m", "tables": 19, "complete": True, "runs": runs,
                "summary": _documented(f"llm/{variant}", sum(shares) / len(shares), {})}

    first = {"documented-m.json": report("asked", [1.0] * 6 + [0.0])}
    before = paper.rq1_documented(first)["rq1_documented"]
    tex = paper.rq1_documented({**first, "documented-m-asked_neutral.json":
                                report("asked_neutral", [0.0] * 6 + [0.0])})["rq1_documented"]
    lines = tex.splitlines()
    asked, later = (next(i for i, line in enumerate(lines) if label in line) for label in
                    ("original names, asked", "neutral names, asked"))
    assert later == asked + 1 and "added after the other results were known" in tex
    assert "m 0/6 (0.031)" in tex and "neutral names, asked" not in before and "0/6" not in before


def test_nfr_ac79_a_tiny_p_value_is_not_printed_as_zero():
    row = _documented("llm/original", 0.0, {"single_column_strict": {"better": 0, "worse": 13, "p": 0.0002}})
    data = {"documented-m.json": {"model": "m", "tables": 19, "complete": True, "summary": row}}
    tex = paper.rq1_documented(data)["rq1_documented"]
    assert "0/13 ($<$0.001)" in tex and "(0.000)" not in tex


def _documented(name, removed, against=None, **more):
    return {name: {"tables": 19, "runs": 57 if against else 19, "not_run": 0, "failed": 3 if against else 0,
                   "removed": removed, "all_removed": 10, "all_removed_tables": [],
                   "all_removed_ci": [0.2886, 0.7555], "useful_removed_per_table": 0.1579, **more,
                   **({"against": against} if against else {})}}


def test_nfr_ac79_documented_table_shows_every_planner_variant_and_sign_test(results, tmp_path):
    simple = ("rule_based", "fixed_recipe", "fixed_recipe_checked", "single_column_strict",
              "single_column_loose")
    rules = {k: v for p in simple for k, v in _documented(f"{p}/original", 0.5768).items()}
    against = {"single_column_strict": {"better": 8, "worse": 1, "p": 0.0391},
               "single_column_loose": {"better": 2, "worse": 5, "p": 0.4531}}
    llm = {k: v for variant in ("original", "neutral", "asked")
           for k, v in _documented(f"llm/{variant}", 0.4321, against).items()}
    before = paper.build(results, tmp_path / "before", figures=False)
    data = {"documented-rules.json": {"model": None, "tables": 19, "complete": True, "summary": rules}}
    assert paper.rq1_documented(data) == {}, "the simple rules alone are no comparison"

    data["documented-m.json"] = {"model": "m:14b-instruct-q4_K_M", "tables": 19, "complete": True,
                                 "summary": {**rules, **llm}}
    tex = paper.rq1_documented(data)["rq1_documented"]
    rows = [line for line in tex.splitlines() if "0.577" in line or "0.432" in line]
    assert len(rows) == 5 + 3
    assert rows[5] == ("m:14b: original names & 3/57 & 0.432 & 10/19 [0.29, 0.76] & 0.16 & "
                       "8/1 (0.039) & 2/5 (0.453) \\\\")
    assert "neutral names" in rows[6] and "asked" in rows[7]

    for name, report in data.items():
        (results / name).write_text(json.dumps(report), encoding="utf-8")
    after = paper.build(results, tmp_path / "after", figures=False)
    assert set(after["tables"]) - set(before["tables"]) == {"rq1_documented"}
    for name in before["tables"]:
        assert (tmp_path / "after" / "tables" / f"{name}.tex").read_bytes() == \
            (tmp_path / "before" / "tables" / f"{name}.tex").read_bytes()


def test_nfr_ac79_an_unfinished_model_is_marked():
    row = _documented("llm/original", 0.4, {}, not_run=7, tables=12)
    data = {"documented-m.json": {"model": "m", "tables": 19, "complete": False, "summary": row}}
    tex = paper.rq1_documented(data)["rq1_documented"]
    assert "m, incomplete" in tex and "10/12" in tex
