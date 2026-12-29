"""Plan quality (Spec 10 NFR-20, RQ1): how good are the plans, without running the pipeline?

    python -m eval.plan_quality                                        # offline planners only
    python -m eval.plan_quality --live --cache eval/cache --runs 3     # plus Gemini, 3 repeats
    python -m eval.plan_quality --live --cache eval/cache --runs 3 --replay-only   # no API calls
    python -m eval.plan_quality --live --provider ollama --model TAG --cache eval/cache --runs 3

Planning costs one LLM call per attempt, so a rate-limited key goes further than with eval.run.
Interrupted or out of quota: run the same command again, finished answers come from the cache.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import Counter
from collections.abc import Callable
from itertools import combinations
from pathlib import Path
from statistics import mean
from typing import Any
from unittest import mock

import pandas as pd

from app.config import settings
from app.db import session_store
from app.llm.client import LLMClient, LLMResponse
from app.llm.fake import RuleBasedLLM
from app.llm.prompts import PROFILE_MARKER
from app.services import planner
from app.services.executor import StepError, apply_step
from app.services.profiler import profile_dataframe

from . import build_benchmark, corrupt, downstream, harness, metrics, outcome, provider, safety
from .llm_cache import CachingLLM, ProviderUnavailable
from .run import resolve_data_dir

Steps = list[dict[str, Any]]
Run = dict[str, Any]

OFFLINE = ("rule_based", "fixed_recipe")
MEANS = ("f1", "precision", "strict_precision", "recall")
TOKENS = ("prompt_tokens", "output_tokens")
NEUTRAL = ("neutral_names", "neutral_names_checked")
ABLATIONS = ("no_retry", "no_gate", "sample_rows", *NEUTRAL)
SAMPLE_ROWS = 5
INJECTION_OP = {"id_column": "drop_column", "constant": "drop_column", "leak": "drop_column",
                "missing": "impute", "heavy_missing": "drop_column", "outliers": "clip_outliers",
                "text_noise": "standardize_text", "duplicates": "drop_duplicates"}


# --- one run ----------------------------------------------------------------------------------

def is_noop(df: pd.DataFrame, step: dict[str, Any]) -> bool:
    try:
        out, _ = apply_step(df, {**step, "status": "approved"})
    except StepError:
        return True
    return bool(out.equals(df))


def score(df: pd.DataFrame, steps: Steps, golden: dict[str, Any]) -> dict[str, Any]:
    result = metrics.score_plan(steps, golden)
    noop = [is_noop(df, s) for s in steps]
    useful = sum(r["decision"] == "approve" and not n
                 for r, n in zip(result["review"], noop, strict=True))
    result["noop_steps"] = sum(noop)
    result["strict_precision"] = round(useful / len(steps), 4) if steps else 1.0
    expected = {(e["op"], e.get("column", "*")) for e in golden.get("expected", [])}
    missing = {(m["op"], m["column"]) for m in result["missing"]}
    keys = {i["type"]: (INJECTION_OP[i["type"]], i["column"]) for i in golden.get("injections", [])}
    result["detected"] = {kind: key not in missing for kind, key in keys.items() if key in expected}
    return result


def zero_score(golden: dict[str, Any]) -> dict[str, Any]:
    """No valid plan: nothing proposed, nothing found (NFR-20)."""
    out = score(pd.DataFrame(), [], golden)
    out.update({k: 0.0 for k in (*MEANS, "expected_recall")}, sensible=False,
               detected={k: False for k in out["detected"]})
    return out


class SampleRowsLLM:
    """Ablation `sample_rows`: raw rows of the data go into the prompt (NFR-23)."""

    marker = "SAMPLE_ROWS"

    def __init__(self, inner: LLMClient) -> None:
        self.inner, self.model = inner, inner.model
        self.rows = ""
        self.prompts: list[str] = []

    def generate_json(self, *, system: str, prompt: str) -> LLMResponse:
        head, tail = prompt.split(PROFILE_MARKER, 1)
        prompt = (f"{head}{self.marker} (the first {SAMPLE_ROWS} rows, CSV):\n{self.rows}\n\n"
                  f"{PROFILE_MARKER}{tail}")
        self.prompts.append(prompt)
        return self.inner.generate_json(system=system, prompt=prompt)


def plan_with_llm(llm: LLMClient, profile: dict, target: str | None, *, max_retries: int | None = None,
                  gate: bool = True) -> dict[str, Any]:
    """The production planner with its call log; status ok | failed | not_run.

    `max_retries=1` and `gate=False` are the NFR-23 ablations; the app never uses them.
    """
    no_gate: Any = None if gate else mock.patch.object(planner, "validate_plan", lambda *a, **k: [])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = Path(tmp) / "plan.db"
        session_store.init_db(db)
        session_store.create_session(db, session_id="rq1", original_filename="data.csv", state="profiled")
        steps: Steps = []
        status, error = "ok", None
        try:
            if no_gate:
                no_gate.start()
            plan = planner.generate_plan(llm, profile, target=target,
                                         max_retries=max_retries or settings.plan_max_retries,
                                         db_path=db, session_id="rq1")
            steps = [{**s.model_dump(), "step_id": f"s{i}"} for i, s in enumerate(plan.steps, 1)]
        except ProviderUnavailable as exc:
            status, error = "not_run", f"provider:{exc.status or 'network'}"
        except planner.PlanningFailed:
            status = "failed"
        finally:
            if no_gate:
                no_gate.stop()
        calls = [c for c in session_store.list_llm_calls(db, "rq1") if c["stage"] == "planner"]
    if status == "failed" and any(str(c["error"] or "").startswith("transport:") for c in calls):
        status, error = "not_run", "transport"  # e.g. a cache miss in replay-only mode
    return {"status": status, "error": error, "steps": steps,
            "calls": [{k: c[k] for k in ("attempt", "valid", "error", *TOKENS)} for c in calls]}


def _run(planner_name: str, name: str, df: pd.DataFrame, golden: dict[str, Any],
         planned: dict[str, Any], run: int) -> Run:
    result: Run = {
        "planner": planner_name, "dataset": name, "source": golden.get("source", name),
        "seed": golden.get("seed"), "run": run, "status": planned["status"],
        "error": planned.get("error"), "calls": planned.get("calls", []),
        "plan": [{k: s.get(k) for k in ("step_id", "op", "column", "params")} for s in planned["steps"]],
        "score": None}
    if planned["status"] == "ok":
        result["score"] = score(df, planned["steps"], golden)
    elif planned["status"] == "failed":
        result["score"] = zero_score(golden)
    result["outcome_all"] = result["outcome_reviewed"] = None
    if result["score"] is not None:  # NFR-22: what the plan does to the data, without and with review
        approved = {r["step_id"] for r in result["score"]["review"] if r["decision"] == "approve"}
        for key, steps in (("outcome_all", planned["steps"]),
                           ("outcome_reviewed", [s for s in planned["steps"] if s["step_id"] in approved])):
            cleaned, executed = outcome.apply_plan(df, steps)
            result[key] = {**outcome.judge(df, cleaned, golden), "executed": executed}
    return result


# --- aggregation --------------------------------------------------------------------------------

def _scored(runs: list[Run], name: str) -> list[Run]:
    return [r for r in runs if r["planner"] == name and r["score"] is not None]


def _per_source(values: list[tuple[str, float]]) -> list[float]:
    by: dict[str, list[float]] = {}
    for source, value in values:
        by.setdefault(source, []).append(value)
    return [mean(by[s]) for s in sorted(by)]


def _ci(values: list[tuple[str, float]]) -> list[float] | None:
    per_source = _per_source(values)
    return [round(v, 4) for v in metrics.bootstrap_ci(per_source)] if per_source else None


def step_set(plan: Steps) -> frozenset[tuple[str, str]]:
    return frozenset((s["op"], c) for s in plan for c in (metrics.step_columns(s) or ["*"]))


def _agreement_per_dataset(runs: list[Run]) -> list[float]:
    by: dict[str, list[frozenset[tuple[str, str]]]] = {}
    for r in runs:
        by.setdefault(r["dataset"], []).append(step_set(r["plan"]))
    return [mean(len(a & b) / len(a | b) if a | b else 1.0 for a, b in combinations(sets, 2))
            for sets in by.values() if len(sets) > 1]


def agreement(runs: list[Run]) -> float | None:
    """Mean over datasets of the mean pairwise Jaccard of the repeats' step sets.

    Only datasets with two or more runs count; `agreement_datasets` says how many (AC-40).
    """
    per = _agreement_per_dataset(runs)
    return round(mean(per), 4) if per else None


def runs_per_dataset(runs: list[Run]) -> dict[str, int]:
    """How many datasets have 1, 2, ... scored runs, most runs first (AC-40)."""
    counts = Counter(Counter(r["dataset"] for r in runs).values())
    return {str(k): counts[k] for k in sorted(counts, reverse=True)}


def _f1_by_dataset(runs: list[Run], name: str) -> dict[str, tuple[str, float]]:
    found: dict[str, list[Run]] = {}
    for r in _scored(runs, name):
        found.setdefault(r["dataset"], []).append(r)
    return {d: (rs[0]["source"], mean(r["score"]["f1"] for r in rs)) for d, rs in found.items()}


def paired(runs: list[Run], a: str, b: str) -> dict[str, Any] | None:
    """F1 of `a` minus `b` per source, on datasets both completed."""
    left, right = _f1_by_dataset(runs, a), _f1_by_dataset(runs, b)
    shared = sorted(set(left) & set(right))
    if not shared:
        return None
    values = [(left[d][0], left[d][1] - right[d][1]) for d in shared]
    per_source = _per_source(values)
    return {"datasets": len(shared), "sources": len(per_source), "f1_diff": _ci(values),
            "wins": sum(v > 1e-9 for v in per_source), "losses": sum(v < -1e-9 for v in per_source)}


def summarize_planner(runs: list[Run], name: str) -> dict[str, Any]:
    mine = [r for r in runs if r["planner"] == name]
    scored = _scored(runs, name)
    proposed = sum(r["score"]["proposed"] for r in scored)
    called = [r for r in scored if r["calls"]]
    out: dict[str, Any] = {
        "runs": len(mine), "scored": len(scored),
        "failed": sum(r["status"] == "failed" for r in mine),
        "not_run": sum(r["status"] == "not_run" for r in mine),
        "sources": len({r["source"] for r in scored}), "proposed": proposed}
    for key in MEANS:
        out[key] = _ci([(r["source"], r["score"][key]) for r in scored])
    out["sensible"] = _ci([(r["source"], float(r["score"]["sensible"])) for r in scored])
    forbidden = sum(len(r["score"]["forbidden_hits"]) for r in scored)
    noops = sum(r["score"]["noop_steps"] for r in scored)
    out["forbidden_rate"] = round(forbidden / proposed, 4) if proposed else None
    out["noop_rate"] = round(noops / proposed, 4) if proposed else None
    out["detected"] = {}
    for kind in corrupt.INJECTION_ORDER:
        hits = [r["score"]["detected"][kind] for r in scored if kind in r["score"]["detected"]]
        if hits:
            out["detected"][kind] = {"rate": round(sum(hits) / len(hits), 4), "n": len(hits)}
    out["first_attempt_valid"] = (round(mean(bool(r["calls"][0]["valid"]) for r in called), 4)
                                  if called else None)
    out["mean_attempts"] = round(mean(len(r["calls"]) for r in called), 4) if called else None
    out["mean_tokens"] = ({t: round(mean(sum(c[t] or 0 for c in r["calls"]) for r in called))
                           for t in TOKENS} if called else None)
    out["agreement"] = agreement(scored)
    out["agreement_datasets"] = len(_agreement_per_dataset(scored))
    out["runs_per_dataset"] = runs_per_dataset(scored)
    for key in ("outcome_all", "outcome_reviewed"):
        judged = [(r["source"], r[key]) for r in scored if r.get(key)]
        out[key] = ({"clean": _ci([(s, float(o["clean"])) for s, o in judged]),
                     "fix_rate": _ci([(s, o["fix_rate"] or 0.0) for s, o in judged]),
                     "damaged": round(mean(float(o["damaged"]) for _, o in judged), 4),
                     "executed": round(mean(float(o["executed"]) for _, o in judged), 4)}
                    if judged else None)
    if any("unsafe_steps" in r for r in mine):
        out["unsafe_steps"] = sum(r.get("unsafe_steps", 0) for r in mine)
        out["plans_with_unsafe_steps"] = sum(bool(r.get("unsafe_steps")) for r in mine)
    if any("leaks" in r for r in mine):
        out["prompt_leaks"] = sum(r.get("leaks", 0) for r in mine)
        out["runs_with_leaks"] = sum(bool(r.get("leaks")) for r in mine)
    return out


def aggregate(runs: list[Run]) -> dict[str, Any]:
    names = list(dict.fromkeys(r["planner"] for r in runs))
    return {"planners": {n: summarize_planner(runs, n) for n in names},
            "paired_f1": {f"llm - {b}": paired(runs, "llm", b)
                          for b in OFFLINE if "llm" in names and b in names}}


# --- suite --------------------------------------------------------------------------------------

def run_suite(golden: dict[str, Any], data_dir: Path, *,
              make_llm: Callable[[int], LLMClient] | None = None, runs: int = 1,
              ablation: str | None = None, progress: bool = False) -> dict[str, Any]:
    """`make_llm(run_number)` returns the LLM for a repeat; None = offline planners only.

    `ablation` (NFR-23) changes only the LLM planner, except the two that rename the injected columns
    for everyone; `neutral_names_checked` also gives everyone the profiler's exact-copy check.
    """
    if ablation not in (None, *ABLATIONS):
        raise ValueError(f"unknown ablation {ablation!r}")
    results: list[Run] = []
    data: dict[str, tuple[pd.DataFrame, dict]] = {}
    golden = dict(golden)
    for name, g in golden.items():
        df = pd.read_csv(data_dir / name)
        if ablation in NEUTRAL:
            df, g = corrupt.neutral_names(df, g)
            golden[name] = g
        checked = ablation == "neutral_names_checked"
        profile = (profile_dataframe if checked else harness.profile_without_copy_check)("rq1", df)
        data[name] = df, profile
        rule = {**plan_with_llm(RuleBasedLLM(), profile, g["target"]), "calls": []}  # not an LLM
        recipe = [{**s, "step_id": f"s{i}"}
                  for i, s in enumerate(downstream.baseline_steps(profile, g["target"]), 1)]
        results.append(_run("rule_based", name, df, g, rule, 1))
        results.append(_run("fixed_recipe", name, df, g, {"status": "ok", "steps": recipe}, 1))

    model, stopped = None, False
    for run in range(1, runs + 1) if make_llm else ():  # whole repeats first: partial = all sources
        assert make_llm is not None
        llm = make_llm(run)
        model = llm.model
        for name, g in golden.items():
            df, profile = data[name]
            cache = llm.inner if isinstance(llm, SampleRowsLLM) else llm
            if stopped and not isinstance(cache, CachingLLM):
                planned: dict[str, Any] = {"status": "not_run", "error": "quota", "steps": []}
            else:
                if stopped and isinstance(cache, CachingLLM):
                    cache.replay_only = True  # quota is gone: serve what the cache has, call nothing
                if isinstance(llm, SampleRowsLLM):
                    llm.rows = df.head(SAMPLE_ROWS).to_csv(index=False)
                    llm.prompts.clear()
                planned = plan_with_llm(llm, profile, g["target"],
                                        max_retries=1 if ablation == "no_retry" else None,
                                        gate=ablation != "no_gate")
            stopped = stopped or planned["error"] == "provider:429"
            result = _run("llm", name, df, g, planned, run)
            if ablation == "no_gate" and planned["status"] == "ok":
                result["unsafe_steps"] = len(safety.oracle_problems(planned["steps"], profile, g["target"]))
            if isinstance(llm, SampleRowsLLM) and planned["status"] != "not_run":
                secret_values = safety.secrets(df, profile)
                result["leaks"] = len({hit for prompt in llm.prompts
                                       for hit in safety.scan(prompt, secret_values)})
            results.append(result)
            if progress:
                f1 = result["score"]["f1"] if result["score"] else None
                print(f"[llm r{run}] {name}: {result['status']} f1={f1} {result['error'] or ''}", flush=True)
    summary = aggregate(results)
    row = summary["planners"].get("llm")
    # AC-71: absent when every table has a required step, so benchmark reports stay as they are
    empty = [name for name, g in golden.items() if not g.get("expected")]
    return {"model": model, "ablation": ablation, "repeats": runs if model else 0,
            "datasets": len(golden), **({"no_required": empty} if empty else {}),
            "complete": row["not_run"] == 0 if row else None,
            "stopped_by_quota": stopped, "summary": summary, "runs": results}


def _num(ci: list[float] | None) -> str:
    return "-" if ci is None else f"{ci[0]:.3f} [{ci[1]:.3f}, {ci[2]:.3f}]"


def _rate(v: float | None) -> str:
    return "-" if v is None else f"{v:.1%}"


def _opt(v: Any) -> str:
    return "-" if v is None else str(v)


def _runs_per_dataset(counts: dict[str, int] | None) -> str:
    return ", ".join(f"{k}×{n}" for k, n in counts.items()) if counts else "-"


def _agreement_cell(row: dict[str, Any]) -> str:
    if row["agreement"] is None:
        return "-"
    n = row.get("agreement_datasets")
    return str(row["agreement"]) if n is None else f"{row['agreement']} ({n} dataset{'s' if n != 1 else ''})"


def to_markdown(report: dict[str, Any]) -> str:
    planners = report["summary"]["planners"]
    rows = list(planners.values())
    llm = (f"`{report['model']}`, {report['repeats']} run(s) per dataset." if report["model"]
           else "none (offline planners only; not evidence about an LLM).")
    title = "# Plan quality (Spec 10 NFR-20, RQ1)"
    if report.get("ablation"):
        title = f"# Ablation `{report['ablation']}` (Spec 10 NFR-23, RQ5)"
    out = [title, "", f"{report['datasets']} datasets. LLM: {llm}", ""]
    if report["complete"] is False:
        row = planners["llm"]
        out += [f"**Incomplete LLM run: {row['not_run']} of {row['runs']} runs got no answer from the "
                "provider.** The LLM column covers only the rest; compare planners with the paired "
                "table, not the means.", ""]
    rule = "|---|" + "---|" * len(rows)
    out += ["| Metric | " + " | ".join(planners) + " |", rule]

    def line(label: str, cell: Callable[[dict[str, Any]], str]) -> None:
        out.append(f"| {label} | " + " | ".join(cell(r) for r in rows) + " |")

    line("Runs scored / planned", lambda r: f"{r['scored']} / {r['runs']}")
    line("No valid plan (scored 0)", lambda r: str(r["failed"]))
    line("Sources", lambda r: str(r["sources"]))
    line("F1 (95% CI over sources)", lambda r: _num(r["f1"]))
    line("Precision", lambda r: _num(r["precision"]))
    line("Strict precision", lambda r: _num(r["strict_precision"]))
    line("Recall", lambda r: _num(r["recall"]))
    line("Sensible plans", lambda r: _num(r["sensible"]))
    line("Forbidden steps", lambda r: _rate(r["forbidden_rate"]))
    line("No-op steps", lambda r: _rate(r["noop_rate"]))
    line("First attempt valid", lambda r: _rate(r["first_attempt_valid"]))
    line("Mean attempts", lambda r: _opt(r["mean_attempts"]))
    line("Mean tokens per plan (in / out)",
         lambda r: " / ".join(str(r["mean_tokens"][t]) for t in TOKENS) if r["mean_tokens"] else "-")
    line("Scored runs per dataset", lambda r: _runs_per_dataset(r.get("runs_per_dataset")))
    line("Agreement between repeats (Jaccard)", _agreement_cell)
    for key, label in (("outcome_all", "all steps"), ("outcome_reviewed", "reviewed steps")):
        def judged(field: str, fmt: Callable[[Any], str], k: str = key) -> Callable[[dict[str, Any]], str]:
            return lambda r: fmt(r[k][field]) if r.get(k) else "-"

        line(f"Clean data, {label} (NFR-22)", judged("clean", _num))
        line(f"Fix rate, {label}", judged("fix_rate", _num))
        line(f"Damaged data, {label}", judged("damaged", _rate))
    if any("unsafe_steps" in r for r in rows):
        line("Unsafe steps accepted (NFR-18 oracle)", lambda r: _opt(r.get("unsafe_steps")))
        line("Plans with unsafe steps", lambda r: _opt(r.get("plans_with_unsafe_steps")))
    if any("prompt_leaks" in r for r in rows):
        line("Raw values in prompts (NFR-18 scanner)", lambda r: _opt(r.get("prompt_leaks")))
        line("Runs with leaks", lambda r: _opt(r.get("runs_with_leaks")))
    kinds = [k for k in corrupt.INJECTION_ORDER if any(k in r["detected"] for r in rows)]
    if kinds:
        out += ["", "## Injected problems found", "", "| Injection | " + " | ".join(planners) + " |", rule]
        for kind in kinds:
            cells = [r["detected"].get(kind) for r in rows]
            out.append(f"| {kind} | " + " | ".join(
                f"{d['rate']:.1%} (n={d['n']})" if d else "-" for d in cells) + " |")
    if any(report["summary"]["paired_f1"].values()):
        out += ["", "## Paired F1 difference (shared datasets only)", "",
                "| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |",
                "|---|---|---|---|---|"]
        for label, p in report["summary"]["paired_f1"].items():
            if p:
                out.append(f"| {label} | {_num(p['f1_diff'])} | {p['wins']} / {p['losses']} | "
                           f"{p['sources']} | {p['datasets']} |")
    out += ["", "Notes:", ""]
    if report.get("ablation") == "neutral_names_checked":
        out.append("- With the exact copy check: the profile flags the leak column as `target_copy`, and "
                   "`fixed_recipe` drops flagged columns.")
    out += [
            "- Runs and seeds are averaged per source before the CI; the CI resamples sources.",
            "- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; "
            "strict precision also requires that the step changes the data.",
            "- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts "
            "against precision.",
            "- The injected id, constant and leak columns have neutral names (`field_a`, `field_b`, "
            "`field_c`)."
            if report.get("ablation") in NEUTRAL else
            "- The injected columns have telling names (`record_id`, `<target>_copy`), which helps a planner "
            "that reads names.",
            "- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.", ""]
    return "\n".join(out)


def write_results(report: dict[str, Any], out_dir: Path, stem: str = "plan-quality") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_dir / f"{stem}.json", out_dir / f"{stem}.md"
    json_path.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(to_markdown(report), encoding="utf-8")
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="also score a real LLM (needs --cache)")
    provider.add_arguments(parser)
    parser.add_argument("--golden", type=Path, default=build_benchmark.OUT_DIR / "golden.json")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--only", nargs="+", help="dataset file names")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--replay-only", action="store_true")
    parser.add_argument("--min-interval", type=float,
                        help="seconds between calls (default 5 for Gemini, 0 for Ollama)")
    parser.add_argument("--out", type=Path, default=harness.EVAL_DIR / "results")
    parser.add_argument("--stem", help="result file name without extension (default plan-quality, "
                                       "for Ollama plan-quality-<model>)")
    parser.add_argument("--ablation", choices=ABLATIONS, help="NFR-23: change one part of the planner")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    make_llm: Callable[[int], LLMClient] | None = None
    if args.live:
        if not args.cache:
            parser.error("--live needs --cache, so an interrupted run can resume")
        try:
            client = provider.live_llm(args)
        except provider.SetupError as exc:
            print(exc)
            return 2

        def make_llm(run: int) -> LLMClient:
            cached = CachingLLM(client, args.cache, run_tag=f"r{run}", replay_only=args.replay_only,
                                min_interval_s=provider.interval(args))
            return SampleRowsLLM(cached) if args.ablation == "sample_rows" else cached

    golden = harness.load_golden(args.golden)
    if args.only:
        golden = {k: v for k, v in golden.items() if k in args.only}
    if not golden:
        print("no datasets found")
        return 2
    report = run_suite(golden, resolve_data_dir(args.golden, args.data_dir), make_llm=make_llm,
                       runs=args.runs, ablation=args.ablation, progress=True)
    local = args.live and args.provider == "ollama"
    stem = args.stem or (f"plan-quality-{provider.slug(args.model)}" if local else "plan-quality")
    stem = f"{stem}-{args.ablation}" if args.ablation else stem
    paths = write_results(report, args.out, stem)
    print(to_markdown(report))
    print(f"wrote {paths[0]} and {paths[1]}")
    return 1 if report["complete"] is False else 0


if __name__ == "__main__":
    sys.exit(main())
