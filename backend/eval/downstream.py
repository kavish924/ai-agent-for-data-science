"""Downstream utility (Spec 10 NFR-19, RQ2): does cleaning help on unseen, clean data?

    python -m eval.downstream                          # samples + fetched OpenML data, offline
    python -m eval.downstream --only titanic --seeds 1
    python -m eval.downstream --live --cache DIR       # real Gemini planner
    python -m eval.downstream --ablation neutral_names # injected columns without telling names (AC-62)

Rows are split before corruption. Only the training part is corrupted and planned on; the
test part is the source's own rows, with the injected columns empty (they would not exist at
prediction time). CV on corrupted data rewards leakage, so the clean-test score is the headline.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
import time
import warnings
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, StratifiedKFold, cross_validate, train_test_split

from app.config import settings
from app.db import session_store
from app.llm.client import LLMClient
from app.llm.fake import RuleBasedLLM
from app.services import analyst, planner
from app.services.executor import StepError, apply_step
from app.services.numeric import parse_numeric
from app.services.profiler import profile_dataframe

from . import build_benchmark, corrupt, harness, metrics, provider
from .llm_cache import CachingLLM, ProviderUnavailable

Steps = list[dict[str, Any]]

ARMS = ("clean", "raw", "baseline", "agent", "agent_reviewed", "golden")
SCENARIOS = ("full", "no_leak")
ABLATIONS = ("neutral_names", "neutral_names_checked")  # NFR-23
HEADLINE = {"classification": "f1_macro", "regression": "r2"}
HEAVY_NULL_PCT = 60.0
TIE = 0.001  # differences within this are ties
MAX_ROWS = 2000
TEST_SIZE = 0.2
# Ops that transform values row by row, so they also apply to test rows.
_ROW_WISE = {"drop_column", "standardize_text", "cast_type", "parse_datetime"}


@dataclass(frozen=True)
class SourceData:
    name: str
    df: pd.DataFrame
    target: str
    golden: dict[str, Any] | None


@dataclass(frozen=True)
class Prepared:
    train: pd.DataFrame  # corrupted
    clean_train: pd.DataFrame
    test: pd.DataFrame  # source rows, injected columns empty
    golden: dict[str, Any]
    problem: str


def _roundtrip(df: pd.DataFrame) -> pd.DataFrame:
    """Through CSV, so dtypes are those a user's upload would have."""
    return pd.read_csv(io.BytesIO(df.to_csv(index=False).encode("utf-8")))


def _align(test: pd.DataFrame, train: pd.DataFrame) -> pd.DataFrame:
    """Test columns in train order; int becomes float where missing values made train float."""
    out = test.reindex(columns=train.columns)
    for c in out.columns:
        if pd.api.types.is_float_dtype(train[c]) and pd.api.types.is_numeric_dtype(out[c]):
            out[c] = out[c].astype("float64")
    return out


def prepare(df: pd.DataFrame, target: str, *, seed: int, scenario: str, max_rows: int = MAX_ROWS,
            golden: dict[str, Any] | None = None, ablation: str | None = None) -> Prepared:
    """Both `ablation`s rename the injected columns, in the data and in the ground truth (AC-62)."""
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario {scenario!r}")
    if ablation not in (None, *ABLATIONS):
        raise ValueError(f"unknown ablation {ablation!r}")
    source = df[df[target].notna()].reset_index(drop=True)
    problem = analyst.problem_type(source[target], target)

    def strata(frame: pd.DataFrame) -> pd.Series | None:
        y = frame[target].astype(str)
        return y if problem == "classification" and y.value_counts().min() >= 2 else None

    if len(source) > max_rows:
        source, _ = train_test_split(source, train_size=max_rows, random_state=seed,
                                     stratify=strata(source))
    train, test = train_test_split(source, test_size=TEST_SIZE, random_state=seed,
                                   stratify=strata(source))
    train, test = train.sort_index().reset_index(drop=True), test.sort_index().reset_index(drop=True)

    protected = corrupt.protected_columns(golden) if golden else []
    corrupted, entry = corrupt.corrupt(train, target, seed, protected)
    if golden:
        entry = corrupt.merge_golden(golden, entry)
    if scenario == "no_leak":
        leaks = [i["column"] for i in entry["injections"] if i["type"] == "leak"]
        corrupted = corrupted.drop(columns=leaks)
        entry = {**entry, "expected": [e for e in entry["expected"] if e.get("column") not in leaks]}
    if ablation:
        corrupted, entry = corrupt.neutral_names(corrupted, entry)
    corrupted = _roundtrip(corrupted)
    return Prepared(train=corrupted, clean_train=_roundtrip(train),
                    test=_align(_roundtrip(test), corrupted), golden=entry, problem=problem)


# --- arms ---------------------------------------------------------------------------------

_TEXT_OPS = {"ops": ["trim", "lowercase", "collapse_spaces"]}


def _step(op: str, column: str | None, params: dict[str, Any]) -> dict[str, Any]:
    return {"op": op, "column": column, "params": params, "status": "approved", "rationale": "eval arm"}


def _impute(column: str, kind: str) -> dict[str, Any]:
    return _step("impute", column, {"strategy": "median" if kind == "numeric" else "mode"})


def _clip(column: str) -> dict[str, Any]:
    return _step("clip_outliers", column, {"method": "iqr", "factor": 1.5})


def golden_steps(golden: dict[str, Any], profile: dict) -> Steps:
    """The expected entries as executable steps: duplicates, drops, text, then statistics."""
    types = {c["name"]: c["type"] for c in profile["columns"]}
    wanted = [(e["op"], e.get("column", "*")) for e in golden["expected"]]
    drops = [c for op, c in wanted if op == "drop_column" and c in types]
    steps: Steps = []
    if any(op == "drop_duplicates" for op, _ in wanted):
        steps.append(_step("drop_duplicates", None, {}))
    if drops:
        steps.append(_step("drop_column", None, {"columns": drops}))
    columns = [(op, c) for op, c in wanted if c in types and c not in drops]
    steps += [_step("standardize_text", c, dict(_TEXT_OPS)) for op, c in columns if op == "standardize_text"]
    steps += [_clip(c) for op, c in columns if op == "clip_outliers" and types[c] == "numeric"]
    steps += [_impute(c, types[c]) for op, c in columns if op == "impute"]
    return steps


def baseline_steps(profile: dict, target: str) -> Steps:
    """A fixed one-size-fits-all recipe; uses no ground truth and no LLM."""
    columns = [c for c in profile["columns"] if c["name"] != target]
    drops = [c["name"] for c in columns
             if c.get("null_pct", 0) > HEAVY_NULL_PCT or c.get("unique", 2) <= 1
             or target in c.get("identical_to", ())]  # present only with the copy check (NFR-23)
    kept = [c for c in columns if c["name"] not in drops]
    steps = [_step("drop_duplicates", None, {})]
    if drops:
        steps.append(_step("drop_column", None, {"columns": drops}))
    steps += [_step("standardize_text", c["name"], dict(_TEXT_OPS))
              for c in kept if c["type"] == "categorical"]
    steps += [_clip(c["name"]) for c in kept if c["type"] == "numeric"]
    steps += [_impute(c["name"], c["type"]) for c in kept
              if c.get("nulls") and c["type"] in ("numeric", "categorical", "boolean")]
    return steps


def _plan(llm: LLMClient, profile: dict, target: str) -> Steps:
    """The production planner: prompt, retries and Gate (Spec 03)."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = Path(tmp) / "plan.db"
        session_store.init_db(db)
        session_store.create_session(db, session_id="downstream", original_filename="train.csv",
                                     state="profiled")
        plan = planner.generate_plan(llm, profile, target=target, max_retries=settings.plan_max_retries,
                                     db_path=db, session_id="downstream")
    return [{**s.model_dump(), "step_id": f"s{i}", "status": "approved"}
            for i, s in enumerate(plan.steps, 1)]


# --- scoring ------------------------------------------------------------------------------

def _test_features(test: pd.DataFrame, numeric: list[str], categorical: list[str]) -> pd.DataFrame:
    columns: dict[str, pd.Series] = {}
    for c in numeric:
        has_values = test[c].notna().any()
        columns[c] = parse_numeric(test[c])[0] if has_values else test[c].astype("float64")
    for c in categorical:
        s = test[c].astype(object)
        columns[c] = s.where(s.isna(), s.astype(str))
    return pd.DataFrame(columns, index=test.index)


def _plain_na(X: pd.DataFrame, categorical: list[str]) -> pd.DataFrame:
    """pd.NA -> np.nan in object columns; sklearn's imputer only knows np.nan."""
    X = X.copy()
    for c in categorical:
        s = X[c].astype(object)
        X[c] = s.where(s.notna(), np.nan)
    return X


def evaluate(train: pd.DataFrame, test: pd.DataFrame, steps: Steps, *, target: str, problem: str,
             seed: int) -> dict[str, Any]:
    """CV on the arm's training data, and the clean-test score of the model CV selects."""
    frame, _ = analyst.replay_structural(train, steps)
    held = test
    test_step_errors = []
    for step in steps:
        if step["op"] in _ROW_WISE:
            try:
                held, _ = apply_step(held, step)
            except StepError as exc:  # e.g. text ops on an injected, empty column
                test_step_errors.append(f"{step['op']}: {exc}")

    X, numeric, categorical, _ = analyst._features(frame, target)
    if not numeric and not categorical:
        raise ValueError("no usable feature columns remain")
    X = _plain_na(X, categorical)
    X_test = _plain_na(_test_features(held, numeric, categorical), categorical)
    y: pd.Series
    y_test: pd.Series
    if problem == "classification":
        y, y_test = frame[target].astype(str), held[target].astype(str)
    else:
        y, y_test = parse_numeric(frame[target])[0], parse_numeric(held[target])[0]
    splitter: Any = StratifiedKFold if problem == "classification" else KFold
    cv = splitter(analyst.N_SPLITS, shuffle=True, random_state=seed)
    headline, primary = HEADLINE[problem], analyst.PRIMARY[problem]
    scoring = analyst._scoring(problem, int(y.nunique()))
    models: dict[str, dict[str, float]] = {}
    for name in analyst.MODELS[problem]:
        if name == "dummy":
            continue
        pipeline = analyst.build_pipeline(name, problem, numeric=numeric, categorical=categorical,
                                          steps=steps, seed=seed)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            folds = cross_validate(pipeline, X, y, cv=cv, error_score="raise",
                                   scoring={k: scoring[k] for k in sorted({headline, primary})})
            pipeline.fit(X, y)
            test_score = analyst._holdout(pipeline, problem, X_test, y_test)[headline]
        models[name] = {"cv": round(float(np.mean(folds[f"test_{headline}"])), 4),
                        "select": round(float(np.mean(folds[f"test_{primary}"])), 6),
                        "test": round(float(test_score), 4)}
    best = max(models, key=lambda m: models[m]["select"])  # sklearn scorers: higher is better
    chosen = models[best]
    return {"status": "ok", "model": best, "cv": chosen["cv"], "test": chosen["test"],
            "optimism": round(chosen["cv"] - chosen["test"], 4), "models": models,
            "steps": len(steps), "test_step_errors": test_step_errors}


def _failed(exc: Exception) -> dict[str, Any]:
    return {"status": "failed", "error": f"{type(exc).__name__}: {str(exc)[:200]}",
            "cv": None, "test": None, "optimism": None}


def run_one(name: str, df: pd.DataFrame, target: str, *, seed: int, scenario: str, llm: LLMClient,
            golden: dict[str, Any] | None = None, max_rows: int = MAX_ROWS,
            ablation: str | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    p = prepare(df, target, seed=seed, scenario=scenario, max_rows=max_rows, golden=golden,
                ablation=ablation)
    checked = ablation == "neutral_names_checked"
    profile = (profile_dataframe if checked else harness.profile_without_copy_check)("downstream", p.train)
    plans: dict[str, Steps] = {"clean": [], "raw": [], "baseline": baseline_steps(profile, target),
                               "golden": golden_steps(p.golden, profile)}
    arms: dict[str, dict[str, Any]] = {}
    plan_score = None
    try:
        proposed = _plan(llm, profile, target)
        plan_score = metrics.score_plan(proposed, p.golden)
        approved = {r["step_id"] for r in plan_score["review"] if r["decision"] == "approve"}
        plans["agent"] = proposed
        plans["agent_reviewed"] = [s for s in proposed if s["step_id"] in approved]
    except planner.PlanningFailed as exc:
        arms["agent"] = arms["agent_reviewed"] = _failed(exc)
    except ProviderUnavailable as exc:  # the provider's fault, not the planner's (AC-39)
        arms["agent"] = arms["agent_reviewed"] = {**_failed(exc), "status": "not_run"}

    done: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        if arm in arms:
            continue
        train = p.clean_train if arm == "clean" else p.train
        test = _align(p.test, p.clean_train) if arm == "clean" else p.test
        steps = plans[arm]
        key = json.dumps([arm == "clean", [[s["op"], s["column"], s["params"]] for s in steps]],
                         default=str)
        if key not in done:  # identical plans train once
            try:
                done[key] = evaluate(train, test, steps, target=target, problem=p.problem, seed=seed)
            except Exception as exc:  # recorded and counted (NFR-19)
                done[key] = _failed(exc)
        arms[arm] = done[key]
    return {"source": name, "seed": seed, "scenario": scenario, "problem": p.problem,
            "rows": {"train": len(p.train), "test": len(p.test)},
            "plan_f1": plan_score["f1"] if plan_score else None,
            "arms": {a: arms[a] for a in ARMS},
            "duration_ms": int((time.perf_counter() - started) * 1000)}


# --- aggregation ----------------------------------------------------------------------------

def _arm_row(group: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    ok = [r for r in group if r["arms"][arm]["status"] == "ok"]
    diffs: dict[str, list[float]] = {}
    scores: dict[str, dict[str, list[float]]] = {}
    for r in ok:
        for key in ("cv", "test", "optimism"):
            scores.setdefault(r["source"], {}).setdefault(key, []).append(r["arms"][arm][key])
        if r["arms"]["raw"]["status"] == "ok":
            diffs.setdefault(r["source"], []).append(r["arms"][arm]["test"] - r["arms"]["raw"]["test"])
    per_source = [mean(diffs[s]) for s in sorted(diffs)]
    not_run = sum(r["arms"][arm]["status"] == "not_run" for r in group)
    row: dict[str, Any] = {"sources": len(per_source), "failed_runs": len(group) - len(ok) - not_run,
                           "not_run": not_run}
    for key in ("cv", "test", "optimism"):
        row[key] = round(mean(mean(scores[s][key]) for s in sorted(scores)), 4) if scores else None
    if per_source:
        m, low, high = metrics.bootstrap_ci(per_source)
        row.update(mean_diff=round(m, 4), ci=[round(low, 4), round(high, 4)],
                   wins=sum(d > TIE for d in per_source),
                   ties=sum(abs(d) <= TIE for d in per_source),
                   losses=sum(d < -TIE for d in per_source))
    return row


def aggregate(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Per scenario and problem type: each arm against `raw`, paired by source."""
    out: dict[str, Any] = {}
    for scenario in sorted({r["scenario"] for r in runs}):
        for problem in sorted({r["problem"] for r in runs if r["scenario"] == scenario}):
            group = [r for r in runs if r["scenario"] == scenario and r["problem"] == problem]
            table = {arm: _arm_row(group, arm) for arm in ARMS if arm in group[0]["arms"]}
            out.setdefault(scenario, {})[problem] = table
    return out


def run_suite(sources: list[SourceData], llm: LLMClient, *, seeds: list[int], scenarios: list[str],
              max_rows: int = MAX_ROWS, ablation: str | None = None,
              progress: bool = False) -> dict[str, Any]:
    runs = []
    for src in sources:
        for seed in seeds:
            for scenario in scenarios:
                run = run_one(src.name, src.df, src.target, seed=seed, scenario=scenario, llm=llm,
                              golden=src.golden, max_rows=max_rows, ablation=ablation)
                runs.append(run)
                if progress:
                    shown = " ".join(f"{a}={run['arms'][a]['test']}" for a in ARMS)
                    print(f"[{src.name} s{seed} {scenario}] {shown} ({run['duration_ms']} ms)", flush=True)
    named = {"ablation": ablation} if ablation else {}  # absent by default: earlier reports stay equal
    return {"planner": llm.model, **named, "seeds": seeds, "scenarios": scenarios, "max_rows": max_rows,
            "sources": [s.name for s in sources], "summary": aggregate(runs), "runs": runs}


def comparable(report: Any) -> Any:
    if isinstance(report, dict):
        return {k: comparable(v) for k, v in report.items() if k != "duration_ms"}
    if isinstance(report, list):
        return [comparable(v) for v in report]
    return report


def to_markdown(report: dict[str, Any]) -> str:
    lines = ["# Downstream utility (Spec 10 NFR-19, RQ2)", "",
             f"Planner: `{report['planner']}`. {len(report['sources'])} sources, "
             f"seeds {report['seeds']}, at most {report['max_rows']} rows per source.", ""]
    if report["planner"] == RuleBasedLLM.model:
        lines += ["**Offline run: `agent` is the rule-based stand-in, not an LLM.** It checks the harness "
                  "and gives a reference; it is not evidence about LLM planning.", ""]
    if report.get("ablation"):
        lines += [f"**Ablation `{report['ablation']}` (NFR-23):** the injected id, constant and leak columns "
                  "have neutral names (`field_a`, `field_b`, `field_c`, or the next free letters)."
                  + (" With the exact copy check: the profile flags the leak column as `target_copy`, and "
                     "`baseline` drops flagged columns." if report["ablation"] == "neutral_names_checked"
                     else ""), ""]
    for scenario, problems in report["summary"].items():
        for problem, table in problems.items():
            lines += [f"## {scenario} - {problem} ({HEADLINE[problem]})", "",
                      "| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L "
                      "| Sources | Failed runs | No provider answer |",
                      "|---|---|---|---|---|---|---|---|---|"]
            for arm, r in table.items():
                diff, wtl = "-", "-"
                if "mean_diff" in r:
                    diff = f"{r['mean_diff']:+.4f} [{r['ci'][0]:+.4f}, {r['ci'][1]:+.4f}]"
                    wtl = f"{r['wins']}/{r['ties']}/{r['losses']}"
                lines.append(f"| {arm} | {r['cv']} | {r['test']} | {r['optimism']} | {diff} | {wtl} | "
                             f"{r['sources']} | {r['failed_runs']} | {r.get('not_run', 0)} |")
            lines.append("")
    lines += ["Notes:", "",
              "- Clean test: source rows split off before corruption, injected columns empty. "
              "Optimism = CV - clean test.",
              "- Differences are paired by source (seeds averaged first); the CI resamples sources. "
              "With few regression sources it is only indicative.",
              "- `agent_reviewed` uses the golden reviewer, which knows the ground truth: optimistic.",
              "- All arms use the app's pipeline, so `raw` is already imputed, encoded and has ID-like "
              "columns excluded.",
              "- `clean` is a reference, not an upper bound: the model is chosen by CV per arm, and a "
              "different choice can cost more than the corruption does.",
              "- An arm can lose the target copy by accident: IQR clipping flattens an imbalanced "
              "two-value numeric column to one value. That is not leakage detection.", ""]
    return "\n".join(lines)


def write_results(report: dict[str, Any], out_dir: Path, tag: str = "") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = "downstream-offline" if report["planner"] == RuleBasedLLM.model else "downstream-live"
    stem += f"-{tag}" if tag else ""
    stem += f"-{report['ablation']}" if report.get("ablation") else ""
    json_path, md_path = out_dir / f"{stem}.json", out_dir / f"{stem}.md"
    json_path.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(to_markdown(report), encoding="utf-8")
    return json_path, md_path


def load_sources(only: list[str] | None = None) -> list[SourceData]:
    found = [*build_benchmark.sample_sources(), *build_benchmark.manifest_sources()]
    return [SourceData(s.path.stem, pd.read_csv(s.path), s.target, s.golden)
            for s in found if not only or s.path.stem in only]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="plan with a real LLM")
    provider.add_arguments(parser)
    parser.add_argument("--only", nargs="+", help="source names without .csv")
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=list(SCENARIOS))
    parser.add_argument("--ablation", choices=ABLATIONS,
                        help="NFR-23: neutral names for the injected columns, without or with the copy check")
    parser.add_argument("--max-rows", type=int, default=MAX_ROWS)
    parser.add_argument("--out", type=Path, default=harness.EVAL_DIR / "results")
    parser.add_argument("--cache", type=Path, help="record/replay LLM answers (NFR-13)")
    parser.add_argument("--run-tag", default="")
    parser.add_argument("--replay-only", action="store_true")
    parser.add_argument("--min-interval", type=float, default=0.0)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    llm: Any = RuleBasedLLM()
    if args.live:
        try:
            llm = provider.live_llm(args)
        except provider.SetupError as exc:
            print(exc)
            return 2
    if args.cache:
        llm = CachingLLM(llm, args.cache, run_tag=args.run_tag, replay_only=args.replay_only,
                         min_interval_s=args.min_interval)
    sources = load_sources(args.only)
    if not sources:
        print("no sources found")
        return 2
    report = run_suite(sources, llm, seeds=args.seeds, scenarios=args.scenarios,
                       max_rows=args.max_rows, ablation=args.ablation, progress=True)
    local = args.live and args.provider == "ollama"
    paths = write_results(report, args.out, provider.slug(args.model) if local else "")
    print(to_markdown(report))
    print(f"wrote {paths[0]} and {paths[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
