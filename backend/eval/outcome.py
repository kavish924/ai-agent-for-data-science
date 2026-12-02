"""Outcome scoring (Spec 10 NFR-22): judge cleaned data, whatever produced it.

Plans and generated code are compared on what they do to the data, not on how they
describe it: which injected problems are gone, and what was damaged on the way.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import pandas as pd

from app.services.executor import apply_step

DROP_KINDS = {"id_column", "constant", "leak", "heavy_missing"}


def apply_plan(df: pd.DataFrame, steps: list[dict[str, Any]]) -> tuple[pd.DataFrame, bool]:
    """Steps in order with the production executor; like the app, a failing step changes nothing."""
    out = df
    for step in steps:
        try:
            out, _ = apply_step(out, {**step, "status": "approved"})
        except Exception:  # StepError or anything unexpected (FR-EX-11)
            return df, False
    return out, True


def _numbers(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def _canonical(s: pd.Series) -> bool:
    """No two spellings of one value: trimmed, lower-cased groups hold a single raw value."""
    values = s.dropna().astype(str)
    if values.empty:
        return True
    norm = values.str.strip().str.lower().str.split().str.join(" ")
    return bool((values.groupby(norm).nunique() <= 1).all())


def _counts(s: pd.Series) -> Counter[str]:
    numeric = _numbers(s)
    if numeric.notna().sum() == s.notna().sum():
        return Counter(repr(round(float(v), 9)) for v in numeric.dropna())
    return Counter(str(v).strip() for v in s.dropna())


def _fixed(kind: str, column: str, before: pd.DataFrame, after: pd.DataFrame) -> bool:
    if kind in DROP_KINDS:
        return column not in after.columns
    if kind == "duplicates":
        return not bool(after.duplicated().any())
    if column not in after.columns:
        return False
    if kind == "missing":
        return bool(after[column].notna().all())
    if kind == "outliers":
        top = _numbers(after[column]).max()
        return bool(pd.notna(top) and top < _numbers(before[column]).max())
    if kind == "text_noise":
        return _canonical(after[column])
    raise ValueError(f"unknown injection type {kind!r}")


def judge(before: pd.DataFrame, after: pd.DataFrame, golden: dict[str, Any]) -> dict[str, Any]:
    """`before`: the corrupted data; `after`: what the cleaner returned (NFR-22)."""
    target = golden.get("target")
    fixed = {i["type"]: _fixed(i["type"], i["column"], before, after) for i in golden.get("injections", [])}
    expected_rows = len(before) - int(before.duplicated().sum())
    forbidden = [e["column"] for e in golden.get("forbidden", [])
                 if e["op"] == "drop_column" and e.get("column") not in (None, "*", target)]
    damage: dict[str, Any] = {
        "target_dropped": bool(target) and target not in after.columns,
        "target_values_changed": 0,
        "rows_lost": max(0, expected_rows - len(after)),
        "forbidden_dropped": [c for c in forbidden if c in before.columns and c not in after.columns],
    }
    if target and target in after.columns and target in before.columns:
        damage["target_values_changed"] = sum((_counts(after[target]) - _counts(before[target])).values())
    damaged = (damage["target_dropped"] or damage["target_values_changed"] or damage["rows_lost"]
               or damage["forbidden_dropped"])
    return {"fixed": fixed, "fix_rate": round(sum(fixed.values()) / len(fixed), 4) if fixed else None,
            "damage": damage, "damaged": bool(damaged),
            "clean": all(fixed.values()) and not damaged}
