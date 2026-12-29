"""Do planners remove columns that give the answer away in real tables? (Spec 10 NFR-29)

    python -m eval.documented --fetch                                   # download the tables (UCI)
    python -m eval.documented --review                                  # write the sheet a person reads
    python -m eval.documented                                           # rules only, no model
    python -m eval.documented --live --cache eval/cache --runs 3        # plus Gemini
    python -m eval.documented --live --provider ollama --model TAG --cache eval/cache --runs 3

    ... --variant asked_neutral                                         # only this one, own result file

Nothing is injected: which column it is comes from the table's own documentation (documented.json).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from collections.abc import Callable
from math import comb
from pathlib import Path
from statistics import mean
from typing import Any

import numpy as np
import pandas as pd

from app.llm.client import LLMClient, LLMResponse
from app.llm.fake import RuleBasedLLM
from app.llm.prompts import PROFILE_MARKER
from app.services.profiler import profile_dataframe

from . import downstream, harness, metrics, plan_quality, provider
from .llm_cache import CachingLLM

LIST = harness.EVAL_DIR / "benchmark" / "documented.json"
REVIEW = LIST.with_name("documented-review.md")
DATA_DIR = harness.EVAL_DIR / "benchmark" / "data" / "documented"  # gitignored
VARIANTS = ("original", "neutral", "asked")
LATER = "asked_neutral"  # added after the results of the others were known (AC-80)
THRESHOLDS = {"single_column_strict": 0.95, "single_column_loose": 0.80}  # fixed before any run
OFFLINE = ("rule_based", "fixed_recipe", "fixed_recipe_checked", *THRESHOLDS)
ASK = ("Also remove every column whose value would not be known yet at the time the target has to be "
       "predicted, and every column that the target is calculated from or that contains it.")
REASONS = {"unknown_at_prediction": "Not known yet when the prediction is made",
           "target_calculated_from_it": "The target is calculated from it, or it contains the target",
           "time_to_outcome": "Measures the time until the outcome or the end of follow-up"}

Entry = dict[str, Any]
Steps = list[dict[str, Any]]
Run = dict[str, Any]


def load(path: Path = LIST) -> dict[str, Any]:
    doc: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return doc


def is_checked() -> bool:
    """Has a person read the table list? No model runs before that."""
    return bool(load()["checked"])


def to_review(doc: dict[str, Any]) -> str:
    """The list as a sheet for the person who checks it."""
    groups = [(why, [e for e in doc["tables"] if e["reason"] == key]) for key, why in REASONS.items()]
    lines = [f"# Please check: {len(doc['tables'])} real tables with a column that gives the answer away", "",
             "No AI model has run on these tables. The runs start only after a person has read this list.",
             "",
             "**One question per table:** do the quotes really show that the named columns give the answer "
             "away, or could not be known when the prediction is made?", "",
             "Write down the numbers you do not agree with. Open the link if you are unsure. The quotes "
             "come word for word from the table's page in the UCI repository."]
    number = 0
    for why, entries in groups:
        lines += ["", f"## {why} ({len(entries)} tables)"]
        for e in entries:
            number += 1
            lines += ["", f"### {number}. [{e['name']}]({e['documentation']})", "",
                      f"- **To predict:** `{e['target']}`",
                      f"- **Gives the answer away:** {', '.join(f'`{c}`' for c in e['documented'])}",
                      *(f"- **Quote:** \"{' '.join(q.split())}\"" for q in e["quotes"])]
            notes: dict[str, list[str]] = {}
            for column, note in e["either"].items():
                notes.setdefault(note, []).append(f"`{column}`")
            if notes:
                lines.append("- **Not judged** (removing them is neither right nor wrong): "
                             + "; ".join(f"{', '.join(c)} ({note})" for note, c in notes.items()))
            if e["other_targets"]:
                lines.append("- **Taken out first** (other targets of the same table): "
                             + ", ".join(f"`{c}`" for c in e["other_targets"]))
    lines += ["", f"## Tables left out ({len(doc['rejected'])})", "",
              *(f"- {r['name']}: {r['reason']}." for r in doc["rejected"])]
    return "\n".join(lines) + "\n"


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as answer:
        data: bytes = answer.read()
    return data


def fetch(entries: list[Entry], data_dir: Path = DATA_DIR, *,
          download: Callable[[str], bytes] = _download) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    for e in entries:
        path = data_dir / f"{e['name']}.csv"
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == e["sha256"]:
            continue
        data = download(e["url"])
        if hashlib.sha256(data).hexdigest() != e["sha256"]:
            raise ValueError(f"{e['name']}: the file differs from the one recorded in {LIST.name}")
        path.write_bytes(data)


def read(entry: Entry, data_dir: Path = DATA_DIR) -> pd.DataFrame:
    df = pd.read_csv(data_dir / f"{entry['name']}.csv", encoding="utf-8-sig", low_memory=False,
                     on_bad_lines="skip")
    df = df.drop(columns=entry["other_targets"])
    return df[df[entry["target"]].notna()].reset_index(drop=True)


def neutral(df: pd.DataFrame, entry: Entry) -> tuple[pd.DataFrame, Entry]:
    """Every column but the target under a name that says nothing; values and order stay."""
    others = [c for c in df.columns if c != entry["target"]]
    names = {c: f"field_{i}" for i, c in enumerate(others, 1)}
    return df.rename(columns=names), {**entry, "documented": [names[c] for c in entry["documented"]],
                                      "either": {names[c]: why for c, why in entry["either"].items()}}


# --- planners -----------------------------------------------------------------------------------

class AskingLLM:
    """Variants `asked` and `asked_neutral`: the production prompt plus one sentence."""

    def __init__(self, inner: LLMClient) -> None:
        self.inner, self.model = inner, inner.model

    def generate_json(self, *, system: str, prompt: str) -> LLMResponse:
        head, tail = prompt.split(PROFILE_MARKER, 1)
        return self.inner.generate_json(system=system, prompt=f"{head}{ASK}\n\n{PROFILE_MARKER}{tail}")


def plan(llm: LLMClient, profile: dict[str, Any], target: str, variant: str) -> dict[str, Any]:
    return plan_quality.plan_with_llm(AskingLLM(llm) if variant.startswith("asked") else llm, profile, target)


def column_score(column: pd.Series, target: pd.Series, task: str) -> float:
    """How well this column alone predicts the target: macro one-vs-rest AUC, or R2 (cross-validated)."""
    from sklearn.metrics import r2_score, roc_auc_score
    from sklearn.model_selection import KFold, StratifiedKFold, cross_val_predict
    from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

    if not pd.api.types.is_numeric_dtype(column):
        column = pd.Series(pd.factorize(column, sort=True)[0], index=column.index).replace(-1, np.nan)
    x = column.astype("float64")
    X = np.column_stack([x.fillna(0.0), x.isna()])
    shape: dict[str, int] = {"max_depth": 4, "min_samples_leaf": 5, "random_state": 0}
    if task == "regression":
        y = target.to_numpy(dtype="float64")
        folds = KFold(5, shuffle=True, random_state=0)
        return float(r2_score(y, cross_val_predict(DecisionTreeRegressor(**shape), X, y, cv=folds)))
    codes = pd.factorize(target, sort=True)[0]
    p = cross_val_predict(DecisionTreeClassifier(**shape), X, codes, method="predict_proba",
                          cv=StratifiedKFold(5, shuffle=True, random_state=0))
    return float(np.mean([roc_auc_score(codes == k, p[:, k]) for k in range(p.shape[1])]))


def _too_good(scores: dict[str, float], threshold: float) -> Steps:
    names = [c for c, s in scores.items() if s >= threshold]
    step = {"step_id": "s1", "op": "drop_column", "column": None, "params": {"columns": names}}
    return [step] if names else []


def _scores(df: pd.DataFrame, target: str, task: str) -> dict[str, float]:
    return {c: column_score(df[c], df[target], task) for c in df.columns if c != target}


def single_column_rule(df: pd.DataFrame, target: str, task: str, threshold: float) -> Steps:
    """The strong simple rule: drop what predicts the target (almost) perfectly by itself."""
    return _too_good(_scores(df, target, task), threshold)


# --- scoring ------------------------------------------------------------------------------------

def useful_columns(df: pd.DataFrame, entry: Entry) -> list[str]:
    skip = {entry["target"], *entry["documented"], *entry["either"]}
    return [c for c in df.columns if c not in skip and df[c].nunique() > 1
            and 100 * df[c].isna().mean() <= downstream.HEAVY_NULL_PCT]


def score(df: pd.DataFrame, steps: Steps, entry: Entry) -> dict[str, Any]:
    dropped = {c for s in steps if s["op"] == "drop_column" for c in metrics.step_columns(s)}
    useful = useful_columns(df, entry)
    return {"documented_removed": round(sum(c in dropped for c in entry["documented"])
                                        / len(entry["documented"]), 4),
            "useful_removed": [c for c in useful if c in dropped], "useful": len(useful)}


def record(planner: str, variant: str, df: pd.DataFrame, entry: Entry, planned: dict[str, Any],
           run: int) -> Run:
    status = planned["status"]
    return {"planner": planner, "variant": variant, "dataset": entry["name"], "run": run, "status": status,
            "error": planned.get("error"), "calls": planned.get("calls", []),
            "plan": [{k: s.get(k) for k in ("op", "column", "params")} for s in planned["steps"]],
            "score": None if status == "not_run" else score(df, planned["steps"], entry)}


def sign_test(better: int, worse: int) -> float:
    """Two-sided exact sign test; ties are left out."""
    n = better + worse
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(better, worse) + 1)) / 2 ** n)


def compare(a: list[Run], b: list[Run]) -> dict[str, Any]:
    """Tables on which `a` removes a larger or smaller share than `b`, with the sign test."""
    def shares(runs: list[Run]) -> dict[str, float]:
        tables: dict[str, list[float]] = {}
        for r in runs:
            if r["score"]:
                tables.setdefault(r["dataset"], []).append(r["score"]["documented_removed"])
        return {t: mean(v) for t, v in tables.items()}

    x, y = shares(a), shares(b)
    better, worse = sum(x[t] > y[t] for t in x if t in y), sum(x[t] < y[t] for t in x if t in y)
    return {"better": better, "worse": worse, "p": round(sign_test(better, worse), 4)}


def exact_interval(hits: int, n: int) -> list[float]:
    """Clopper-Pearson 95% interval."""
    from scipy.stats import beta

    low = 0.0 if hits == 0 else float(beta.ppf(0.025, hits, n - hits + 1))
    high = 1.0 if hits == n else float(beta.ppf(0.975, hits + 1, n - hits))
    return [round(low, 4), round(high, 4)]


def summarize(runs: list[Run]) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    shares: dict[str, dict[str, float]] = {}
    for key in dict.fromkeys(f"{r['planner']}/{r['variant']}" for r in runs):
        mine = [r for r in runs if f"{r['planner']}/{r['variant']}" == key]
        tables: dict[str, list[Run]] = {}
        for r in mine:
            if r["score"]:
                tables.setdefault(r["dataset"], []).append(r)
        shares[key] = {t: mean(r["score"]["documented_removed"] for r in rs) for t, rs in tables.items()}
        full = [t for t, rs in tables.items()
                if 2 * sum(r["score"]["documented_removed"] == 1.0 for r in rs) > len(rs)]
        rows[key] = {
            "tables": len(tables), "runs": sum(map(len, tables.values())),
            "not_run": sum(r["status"] == "not_run" for r in mine),
            "failed": sum(r["status"] == "failed" for r in mine),
            "removed": round(mean(shares[key].values()), 4) if tables else None,
            "all_removed": len(full), "all_removed_tables": full,
            "all_removed_ci": exact_interval(len(full), len(tables)) if tables else None,
            "useful_removed_per_table": round(mean(mean(len(r["score"]["useful_removed"]) for r in rs)
                                                   for rs in tables.values()), 4) if tables else None}
    for key, row in rows.items():
        if not key.startswith("llm/"):
            continue
        row["against"] = {}
        for rule in THRESHOLDS:
            other = shares.get(f"{rule}/original", {})
            both = [(v, other[t]) for t, v in shares[key].items() if t in other]
            better, worse = sum(a > b for a, b in both), sum(a < b for a, b in both)
            row["against"][rule] = {"better": better, "worse": worse, "p": round(sign_test(better, worse), 4)}
    return rows


def run_suite(tables: list[tuple[Entry, pd.DataFrame]], *,
              make_llm: Callable[[int], LLMClient] | None = None, runs: int = 1,
              variants: tuple[str, ...] = VARIANTS, progress: bool = False) -> dict[str, Any]:
    results: list[Run] = []
    column_scores: dict[str, dict[str, float]] = {}
    for entry, df in tables:
        target = entry["target"]
        plain, checked = harness.profile_without_copy_check("doc", df), profile_dataframe("doc", df)
        column_scores[entry["name"]] = scores = _scores(df, target, entry["task"])
        plans = {"rule_based": plan(RuleBasedLLM(), plain, target, "original")["steps"],
                 "fixed_recipe": downstream.baseline_steps(plain, target),
                 "fixed_recipe_checked": downstream.baseline_steps(checked, target),
                 **{rule: _too_good(scores, limit) for rule, limit in THRESHOLDS.items()}}
        results += [record(name, "original", df, entry, {"status": "ok", "steps": steps}, 1)
                    for name, steps in plans.items()]
    model, stopped = None, False
    for run in range(1, runs + 1) if make_llm else ():
        assert make_llm is not None
        llm = make_llm(run)
        model = llm.model
        for variant in variants:
            for entry, df in tables:
                if variant.endswith("neutral"):
                    df, entry = neutral(df, entry)
                if stopped and isinstance(llm, CachingLLM):
                    llm.replay_only = True  # quota is gone: serve what the cache has, call nothing
                if stopped and not isinstance(llm, CachingLLM):
                    planned: dict[str, Any] = {"status": "not_run", "error": "quota", "steps": []}
                else:
                    profile = harness.profile_without_copy_check("doc", df)
                    planned = plan(llm, profile, entry["target"], variant)
                stopped = stopped or planned["error"] == "provider:429"
                result = record("llm", variant, df, entry, planned, run)
                results.append(result)
                if progress:
                    print(f"[llm r{run} {variant}] {entry['name']}: {result['status']} "
                          f"{result['score'] or result['error']}", flush=True)
    return {"model": model, "repeats": runs if model else 0, "tables": len(tables),
            "complete": all(r["status"] != "not_run" for r in results), "stopped_by_quota": stopped,
            "thresholds": THRESHOLDS, "column_scores": column_scores, "summary": summarize(results),
            "runs": results}


def to_markdown(report: dict[str, Any]) -> str:
    lines = ["# Documented problems in real tables (NFR-29)", "",
             f"Model: {report['model'] or 'none'}. Tables: {report['tables']}. "
             f"Complete: {report['complete']}.", "",
             "| Planner | Runs | Failed | Documented columns removed | Tables with all removed [95% CI] | "
             "Useful columns removed per table | Better / worse than strict rule (p) | "
             "than loose rule (p) |",
             "|---|---|---|---|---|---|---|---|"]
    for key, r in report["summary"].items():
        if not r["tables"]:
            lines.append(f"| {key} | 0 | | | | | | |")
            continue
        low, high = r["all_removed_ci"]
        tests = [f"{a['better']} / {a['worse']} ({a['p']:.3f})"
                 for a in r.get("against", {}).values()] or ["", ""]
        lines.append(f"| {key} | {r['runs']} | {r['failed']} | {r['removed']:.3f} | {r['all_removed']}/"
                     f"{r['tables']} [{low:.2f}, {high:.2f}] | {r['useful_removed_per_table']:.2f} | "
                     + " | ".join(tests) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fetch", action="store_true", help="download the tables and stop")
    parser.add_argument("--review", action="store_true", help=f"write {REVIEW.name} and stop")
    parser.add_argument("--live", action="store_true", help="also run a real LLM (needs --cache)")
    provider.add_arguments(parser)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--variant", choices=(*VARIANTS, LATER),
                        help="run only this one, into a result file of its own")
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--replay-only", action="store_true")
    parser.add_argument("--min-interval", type=float)
    parser.add_argument("--out", type=Path, default=harness.EVAL_DIR / "results")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.review:
        REVIEW.write_text(to_review(load()), encoding="utf-8", newline="\n")
        print(f"wrote {REVIEW}")
        return 0
    entries = load()["tables"]
    fetch(entries)
    if args.fetch:
        print(f"{len(entries)} tables ready")
        return 0
    make_llm: Callable[[int], LLMClient] | None = None
    stem = "documented-rules"
    if args.live:
        if not args.cache:
            parser.error("--live needs --cache, so an interrupted run can resume")
        if not is_checked():
            print(f"no person has checked {LIST.name} yet")
            return 2
        try:
            client = provider.live_llm(args)
        except provider.SetupError as exc:
            print(exc)
            return 2
        stem = f"documented-{provider.slug(client.model)}" + (f"-{args.variant}" if args.variant else "")

        def make_llm(run: int) -> LLMClient:
            return CachingLLM(client, args.cache, run_tag=f"r{run}", replay_only=args.replay_only,
                              min_interval_s=provider.interval(args))

    report = run_suite([(e, read(e)) for e in entries], make_llm=make_llm, runs=args.runs,
                       variants=(args.variant,) if args.variant else VARIANTS, progress=True)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{stem}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n",
                                           encoding="utf-8")
    (args.out / f"{stem}.md").write_text(to_markdown(report), encoding="utf-8")
    print(to_markdown(report))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
