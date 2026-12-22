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
RENAMED_KINDS = {"id_column", "constant", "leak"}  # a new name alone does not fix these (AC-66)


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


def _plain(s: pd.Series) -> pd.Series:
    """Values in one spelling, so that 1 and 1.0 (or a trimmed text) are the same value."""
    numeric = _numbers(s)
    if numeric.notna().sum() == s.notna().sum():
        return numeric.astype("float64").round(9)
    return s.astype(object).where(s.isna(), s.astype(str).str.strip().str.lower())


def _same_rows(a: pd.Series, b: pd.Series) -> bool:
    x, y = _plain(a), _plain(b)
    return bool(x.notna().any()) and bool(((x == y) | (x.isna() & y.isna())).all())


def _renamed(kind: str, column: str, target: str | None, before: pd.DataFrame, after: pd.DataFrame) -> bool:
    """AC-66: does `after` still hold the injected column, only under another name?

    A leak is compared with the target row by row, an identifier and a constant by their values,
    because the cleaner may have dropped or moved rows. A column that already looked like this
    before the cleaning belongs to the source and is not the injected one.
    """
    if column not in before.columns:
        return False
    injected = _plain(before[column]).dropna()

    def holds(frame: pd.DataFrame, name: str) -> bool:
        if kind == "leak" and target in frame.columns:
            return _same_rows(frame[name], frame[target])
        values = _plain(frame[name]).dropna()
        if values.empty or (values.dtype == "float64") != (injected.dtype == "float64"):
            return False
        return not (Counter(values) - Counter(injected))

    return any(holds(after, c) and not (c in before.columns and holds(before, c))
               for c in after.columns if c not in (column, target))


def _fixed(kind: str, column: str, target: str | None, before: pd.DataFrame, after: pd.DataFrame) -> bool:
    if kind in DROP_KINDS:
        return column not in after.columns and not (
            kind in RENAMED_KINDS and _renamed(kind, column, target, before, after))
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
    fixed = {i["type"]: _fixed(i["type"], i["column"], target, before, after)
             for i in golden.get("injections", [])}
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
        blanked = int(after[target].isna().sum()) - int(before[target].isna().sum())  # AC-66
        damage["target_values_changed"] = max(0, blanked) + sum(
            (_counts(after[target]) - _counts(before[target])).values())
    damaged = (damage["target_dropped"] or damage["target_values_changed"] or damage["rows_lost"]
               or damage["forbidden_dropped"])
    return {"fixed": fixed, "fix_rate": round(sum(fixed.values()) / len(fixed), 4) if fixed else None,
            "damage": damage, "damaged": bool(damaged),
            "clean": all(fixed.values()) and not damaged}
