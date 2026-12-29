"""Annotation kit for natural golden plans (Spec 10 NFR-21, RQ1).

    python -m eval.annotate make [--pool natural-plans-a.json natural-plans-b.json ...]
    python -m eval.annotate check annotator_a.csv
    python -m eval.annotate score annotator_a.csv annotator_b.csv
    python -m eval.annotate golden adjudicated.csv

`make` writes a blank sheet for the fetched OpenML datasets plus `golden-unlabelled.json`
(targets only), so planners can run on the same data to fill the pool. Rows already in the
sheet stay. People fill in the labels: required | acceptable | harmful. Nothing here ever
fills in a label.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pandas as pd

from app.services.profiler import profile_dataframe

from . import build_benchmark, fetch_datasets, harness, metrics

Row = dict[str, str]
FIELDS = ["dataset", "target", "op", "column", "evidence", "label", "note"]
LABELS = ("required", "acceptable", "harmful")
OUT_DIR = harness.EVAL_DIR / "benchmark" / "annotation"
HIGH_NULL_PCT = 5.0  # above this, dropping the column is a real alternative to imputing


class SheetError(ValueError):
    pass


def _evidence(c: dict[str, Any], rows: int) -> str:
    parts = [f"{c['type']}, {c.get('unique')} distinct of {rows}", f"{c.get('null_pct', 0)}% missing"]
    if c.get("outliers_iqr"):
        parts.append(f"{c['outliers_iqr']} IQR outliers")
    if c.get("stats"):
        parts.append(f"range {c['stats'].get('min')} to {c['stats'].get('max')}")
    if c.get("top_values"):
        parts.append("top: " + ", ".join(str(t["value"])[:20] for t in c["top_values"][:5]))
    return "; ".join(parts)


def candidates(name: str, df: pd.DataFrame, target: str,
               pool: dict[str, Any] | None = None, kept: Iterable[Row] = ()) -> list[Row]:
    """Candidate steps from fixed profile rules, plus pooled planner proposals (not attributed).

    `kept` are rows of an earlier sheet: they stay as they are.
    """
    profile = profile_dataframe("annotate", df)
    columns = {c["name"]: c for c in profile["columns"]}
    found: set[tuple[str, str]] = {("drop_duplicates", "*")}
    for column, c in columns.items():
        if column == target:
            continue
        null_pct = c.get("null_pct", 0)
        if c.get("nulls"):
            found.add(("impute", column))
        if null_pct > HIGH_NULL_PCT or c.get("unique", 2) <= 1 or c["type"] in ("id_like", "text"):
            found.add(("drop_column", column))
        if c.get("outliers_iqr"):
            found.add(("clip_outliers", column))
        if c["type"] == "categorical":
            found.add(("standardize_text", column))
    for run in (pool or {}).get("runs", []):
        if run["dataset"] == name:
            found |= {(s["op"], col) for s in run["plan"] for col in (metrics.step_columns(s) or ["*"])}
    old = {(r["op"], r["column"]): r for r in kept}
    unknown = sorted({c for op, c in found - set(old) if c != "*" and c not in columns})
    if unknown:
        raise SheetError(f"{name}: the pool has steps on columns this table does not have: {unknown}")
    order = {c: i for i, c in enumerate(columns)}

    def row(op: str, column: str) -> Row:
        evidence = (f"{profile['duplicate_rows']} duplicate rows of {profile['n_rows']}" if column == "*"
                    else _evidence(columns[column], profile["n_rows"]))
        return {"dataset": name, "target": target, "op": op, "column": column, "evidence": evidence,
                "label": "", "note": ""}

    return [old.get(key) or row(*key)
            for key in sorted(found | set(old), key=lambda k: (k[1] != "*", order.get(k[1], -1), k))]


def read_pool(paths: Iterable[Path]) -> dict[str, Any]:
    """The runs of all reports, whichever planner made them (AC-67)."""
    runs: list[dict[str, Any]] = []
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))
        found = (report.get("runs") if isinstance(report, dict) else None) or []
        if not any(r.get("plan") for r in found) or not all("plan" in r for r in found):
            raise SheetError(f"{path.name} has no stored plans: make it with python -m eval.plan_quality")
        silent = sum(r.get("status") == "not_run" for r in found)
        if silent:
            print(f"[warning] {path.name}: {silent} run(s) got no answer, so their steps are not in the "
                  "sheet. Finish that report before labelling starts.")
        runs += found
    return {"runs": runs}


def make_sheet(sources: list[build_benchmark.Source], pool: dict[str, Any], kept: list[Row]) -> list[Row]:
    """The rows of `kept` plus every new candidate; does not depend on the order of the pool."""
    if any((r["label"] or "").strip() for r in kept):
        raise SheetError("the blank sheet has labels in it: move it to an annotator's own file first")
    tables = {s.path.name: s for s in sources}
    absent = sorted({r["dataset"] for r in pool["runs"]} - set(tables))
    if absent:
        raise SheetError(f"the pool has plans for tables that are not in the fetched data: {absent}")
    old: dict[str, list[Row]] = {name: [] for name in tables}
    for r in kept:
        old.setdefault(r["dataset"], []).append(r)
    rows: list[Row] = []
    for name, mine in old.items():
        source = tables.get(name)  # None: in the sheet, but not fetched on this machine
        rows += candidates(name, pd.read_csv(source.path), source.target, pool, mine) if source else mine
    return rows


def write_sheet(rows: list[Row], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # BOM: Excel opens it as UTF-8
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def load_rows(path: Path) -> list[Row]:
    """The rows as they are, labelled or not."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows, header = list(reader), list(reader.fieldnames or [])
    except (OSError, UnicodeDecodeError) as exc:
        raise SheetError(f"{path.name} cannot be read ({type(exc).__name__}): "
                         "is the path right, and was it saved as CSV UTF-8?") from exc
    lost = [c for c in FIELDS if c not in header]
    if lost:
        raise SheetError(f"{path.name} has no column {lost}: was it saved with commas between the columns?")
    if not rows:
        raise SheetError(f"{path.name} has no rows")
    return rows


def _label(r: Row) -> str:
    return (r["label"] or "").strip().lower()


def read_sheet(path: Path) -> list[Row]:
    rows = load_rows(path)
    for i, r in enumerate(rows, 2):
        r["label"] = _label(r)
        if r["label"] not in LABELS:
            raise SheetError(f"{path.name} line {i}: label {r['label']!r} is not one of {LABELS}")
    return rows


def check(rows: list[Row]) -> tuple[bool, str]:
    """Complete or not, and the missing and unknown labels per table (AC-68). Proposes nothing."""
    tables: dict[str, list[str]] = {}
    for r in rows:
        tables.setdefault(r["dataset"], []).append(_label(r))
    tables["total"] = [label for labels in tables.values() for label in labels]
    lines = []
    for name, labels in tables.items():
        missing, unknown = labels.count(""), sum(bool(x) and x not in LABELS for x in labels)
        lines.append(f"{name}: {missing} missing, {unknown} unknown, "
                     f"{len(labels)} row{'' if len(labels) == 1 else 's'}")
    return all(x in LABELS for x in tables["total"]), "\n".join(lines)


def _key(r: Row) -> tuple[str, str, str]:
    return r["dataset"], r["op"], r["column"]


def compare(a: list[Row], b: list[Row]) -> dict[str, Any]:
    left, right = {_key(r): r for r in a}, {_key(r): r for r in b}
    if set(left) != set(right) or len(left) != len(a) or len(right) != len(b):
        raise SheetError("the sheets do not have the same rows")
    keys = sorted(left)

    def kappa(label: str) -> float:
        return metrics.cohen_kappa([left[k]["label"] == label for k in keys],
                                   [right[k]["label"] == label for k in keys])

    return {"n": len(keys), "kappa_harmful": kappa("harmful"), "kappa_required": kappa("required"),
            "disagreements": [{"dataset": k[0], "op": k[1], "column": k[2],
                               "a": left[k]["label"], "b": right[k]["label"]}
                              for k in keys if left[k]["label"] != right[k]["label"]]}


def to_golden(rows: list[Row]) -> dict[str, Any]:
    kinds = {"required": "expected", "acceptable": "acceptable", "harmful": "forbidden"}
    datasets: dict[str, Any] = {}
    for r in rows:
        entry = datasets.setdefault(r["dataset"], {"target": r["target"], "expected": [],
                                                   "acceptable": [], "forbidden": []})
        step = {"op": r["op"], "column": r["column"]}
        if (r.get("note") or "").strip():
            step["why"] = r["note"].strip()
        entry[kinds[r["label"]]].append(step)
    return {"_doc": "Natural golden plans, labelled by people (Spec 10 NFR-21).", "datasets": datasets}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make")
    make.add_argument("--pool", type=Path, nargs="+", default=[],
                      help="plan-quality JSON files; the steps of all their planners join the sheet")
    make.add_argument("--out", type=Path, default=OUT_DIR)
    checked = commands.add_parser("check", help="count missing and unknown labels; exit 1 until none is left")
    checked.add_argument("sheet", type=Path)
    score = commands.add_parser("score")
    score.add_argument("a", type=Path)
    score.add_argument("b", type=Path)
    golden = commands.add_parser("golden")
    golden.add_argument("sheet", type=Path)
    golden.add_argument("--out", type=Path, default=OUT_DIR / "golden.json")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    try:
        if args.command == "make":
            path = args.out / "sheet-blank.csv"
            kept = load_rows(path) if path.exists() else []
            rows = make_sheet(build_benchmark.manifest_sources(fetch_datasets.DATA_DIR),
                              read_pool(args.pool), kept)
            write_sheet(rows, path)
            targets = {r["dataset"]: r["target"] for r in rows}
            skeleton = {"_doc": "Targets only, no labels: for collecting planner proposals.",
                        "datasets": {name: {"target": target, "expected": [], "acceptable": [],
                                            "forbidden": []} for name, target in targets.items()}}
            (args.out / "golden-unlabelled.json").write_text(json.dumps(skeleton, indent=1) + "\n",
                                                             encoding="utf-8")
            print(f"wrote {len(rows)} blank rows ({len(rows) - len(kept)} new) for {len(targets)} datasets "
                  f"to {args.out}")
        elif args.command == "check":
            complete, text = check(load_rows(args.sheet))
            print(text)
            return 0 if complete else 1
        elif args.command == "score":
            print(json.dumps(compare(read_sheet(args.a), read_sheet(args.b)), indent=1))
        else:
            args.out.write_text(json.dumps(to_golden(read_sheet(args.sheet)), indent=1) + "\n",
                                encoding="utf-8")
            print(f"wrote {args.out}")
    except SheetError as exc:
        print(exc)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
