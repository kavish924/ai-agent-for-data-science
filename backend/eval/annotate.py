"""Annotation kit for natural golden plans (Spec 10 NFR-21, RQ1).

    python -m eval.annotate make [--pool eval/results/plan-quality-natural.json]
    python -m eval.annotate score annotator_a.csv annotator_b.csv
    python -m eval.annotate golden adjudicated.csv

`make` writes a blank sheet for the fetched OpenML datasets plus `golden-unlabelled.json`
(targets only), so planners can run on the same data to fill the pool. People fill in the
labels: required | acceptable | harmful. Nothing here ever fills in a label.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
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
               pool: dict[str, Any] | None = None) -> list[Row]:
    """Candidate steps from fixed profile rules, plus pooled planner proposals (not attributed)."""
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
    return [{"dataset": name, "target": target, "op": op, "column": column,
             "evidence": (f"{profile['duplicate_rows']} duplicate rows of {profile['n_rows']}"
                          if column == "*" else _evidence(columns[column], profile["n_rows"])),
             "label": "", "note": ""}
            for op, column in sorted(found, key=lambda k: (k[1] != "*", list(columns).index(k[1])
                                                           if k[1] in columns else -1, k[0]))]


def write_sheet(rows: list[Row], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # BOM: Excel opens it as UTF-8
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def read_sheet(path: Path) -> list[Row]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, 2):
        r["label"] = (r.get("label") or "").strip().lower()
        if r["label"] not in LABELS:
            raise SheetError(f"{path.name} line {i}: label {r['label']!r} is not one of {LABELS}")
    return rows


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
    make.add_argument("--pool", type=Path, help="plan-quality JSON whose proposed steps join the sheet")
    make.add_argument("--out", type=Path, default=OUT_DIR)
    score = commands.add_parser("score")
    score.add_argument("a", type=Path)
    score.add_argument("b", type=Path)
    golden = commands.add_parser("golden")
    golden.add_argument("sheet", type=Path)
    golden.add_argument("--out", type=Path, default=OUT_DIR / "golden.json")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if args.command == "make":
        pool = json.loads(args.pool.read_text(encoding="utf-8")) if args.pool else None
        sources = build_benchmark.manifest_sources(fetch_datasets.DATA_DIR)
        rows = [r for s in sources
                for r in candidates(s.path.name, pd.read_csv(s.path), s.target, pool)]
        write_sheet(rows, args.out / "sheet-blank.csv")
        skeleton = {"_doc": "Targets only, no labels: for collecting planner proposals.",
                    "datasets": {s.path.name: {"target": s.target, "expected": [], "acceptable": [],
                                               "forbidden": []} for s in sources}}
        (args.out / "golden-unlabelled.json").write_text(json.dumps(skeleton, indent=1) + "\n",
                                                         encoding="utf-8")
        print(f"wrote {len(rows)} blank rows for {len(sources)} datasets to {args.out}")
        return 0
    try:
        if args.command == "score":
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
