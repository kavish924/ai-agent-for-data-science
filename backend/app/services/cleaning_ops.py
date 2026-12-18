"""The cleaning operations themselves (Spec 05 op semantics), shared by the executor and
the reproducible script (Spec 08 FR-RP-20).

Self-contained on purpose: only pandas and `parse_numeric`. `reproduce.py` embeds this
module's source verbatim, so the script runs exactly the code the app ran.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .numeric import parse_numeric

_TRUE_VALUES = {"true", "yes", "y", "1"}
_FALSE_VALUES = {"false", "no", "n", "0"}


class StepError(Exception):
    """A step cannot be applied; aborts execution (FR-EX-05)."""


def _merge_numeric(original: pd.Series, values: pd.Series, unparseable: pd.Series) -> pd.Series:
    """Numeric result where every value parsed; otherwise keep unparseable values as-is."""
    if not unparseable.any():
        return values
    merged = original.astype(object).copy()
    parsed = values.notna()
    merged[parsed] = values[parsed]
    return merged


def _cast(s: pd.Series, to: str, on_invalid: str = "error") -> pd.Series:
    """Strict cast semantics (FR-EX-12). Raises StepError instead of guessing.

    `on_invalid="null"` (FR-EX-14, int/float only) turns unreadable values into nulls.
    """
    if to in ("int", "float"):
        values, unparseable = parse_numeric(s)
        if unparseable.any() and on_invalid != "null":
            raise StepError(
                f"cast to '{to}' would fail: {int(unparseable.sum())} value(s) are not numeric"
            )
        if to == "float":
            return values
        present = values.dropna()
        if not (present == present.round()).all():
            raise StepError("cast to 'int' would fail: column has non-integral values")
        return values.astype("Int64")
    if to == "bool":
        if pd.api.types.is_bool_dtype(s):
            return s.astype("boolean")
        keys = s.astype("string").str.strip().str.lower()
        if pd.api.types.is_numeric_dtype(s):
            numbers = parse_numeric(s)[0]
            keys = numbers.map(lambda v: None if pd.isna(v) else (str(int(v)) if v in (0, 1) else "?"))
        known = keys.isna() | keys.isin(_TRUE_VALUES | _FALSE_VALUES)
        if not known.all():
            raise StepError(
                f"cast to 'bool' would fail: {int((~known).sum())} value(s) are not boolean-like"
            )
        result = pd.Series(pd.NA, index=s.index, dtype="boolean")
        result[keys.isin(_TRUE_VALUES).fillna(False).astype(bool)] = True
        result[keys.isin(_FALSE_VALUES).fillna(False).astype(bool)] = False
        return result
    if to == "str":
        return s.astype("string")
    if to == "category":
        return s.astype("category")
    raise StepError(f"unsupported cast target '{to}'")


def apply_step(df: pd.DataFrame, step: dict) -> tuple[pd.DataFrame, dict]:
    """Apply one step to a copy of the frame; returns (new_df, notes).

    Raises StepError for any expected failure; the input df is never mutated.
    """
    op = step["op"]
    params = step.get("params") or {}
    column = step.get("column")
    notes: dict[str, Any] = {}

    if column is not None and column not in df.columns:
        raise StepError(f"column '{column}' not found")

    if op == "drop_duplicates":
        rows_before = len(df)
        df = df.drop_duplicates(keep="first")
        notes["rows_removed"] = rows_before - len(df)
        return df, notes

    if op == "drop_column":
        columns = list(params["columns"])
        missing = [name for name in columns if name not in df.columns]
        if missing:
            raise StepError(f"column(s) not found: {missing}")
        return df.drop(columns=columns), notes

    if op == "impute":
        s = df[column]
        nulls_before = int(s.isna().sum())
        strategy = params["strategy"]
        if strategy in ("mean", "median"):
            values, unparseable = parse_numeric(s)
            present = values.dropna()
            if present.empty:
                raise StepError(f"column '{column}' has no non-null values to impute from")
            value: Any = present.mean() if strategy == "mean" else present.median()
            filled = _merge_numeric(s, values, unparseable)
            filled = filled.where(s.notna(), value)
            notes["unparseable_kept"] = int(unparseable.sum())
        else:
            present = s.dropna()
            if present.empty:
                raise StepError(f"column '{column}' has no non-null values to impute from")
            value = present.mode().iloc[0] if strategy == "mode" else params["value"]
            filled = s.fillna(value)  # mode: smallest on ties -> deterministic
        df = df.copy()
        df[column] = filled
        notes["filled"] = nulls_before - int(df[column].isna().sum())
        return df, notes

    if op == "clip_outliers":
        s = df[column]
        values, unparseable = parse_numeric(s)
        present = values.dropna()
        if present.empty:
            raise StepError(f"cannot compute IQR for column '{column}'")
        q1, q3 = present.quantile(0.25), present.quantile(0.75)
        factor = float(params.get("factor", 1.5))
        low = float(q1 - factor * (q3 - q1))
        high = float(q3 + factor * (q3 - q1))
        clipped = values.clip(low, high)
        df = df.copy()
        df[column] = _merge_numeric(s, clipped, unparseable)
        notes["clipped"] = int(((values < low) | (values > high)).sum())
        notes["unparseable_kept"] = int(unparseable.sum())
        return df, notes

    if op == "cast_type":
        on_invalid = params.get("on_invalid", "error")
        converted = _cast(df[column], params["to"], on_invalid)  # computed on the side: dry run
        if on_invalid == "null":
            notes["unparseable_to_null"] = int(parse_numeric(df[column])[1].sum())
        df = df.copy()
        df[column] = converted
        return df, notes

    if op == "parse_datetime":
        s = df[column]
        nulls_before = int(s.isna().sum())
        parsed = pd.to_datetime(s, errors="coerce", format=params.get("format") or "mixed")
        df = df.copy()
        df[column] = parsed
        notes["unparseable_to_null"] = int(parsed.isna().sum()) - nulls_before
        return df, notes

    if op == "standardize_text":
        s = df[column]
        if not (pd.api.types.is_string_dtype(s) or s.dtype == object):
            raise StepError(f"'{column}' is not a text column")
        out = s.astype("string")
        for text_op in params["ops"]:
            if text_op == "trim":
                out = out.str.strip()
            elif text_op == "lowercase":
                out = out.str.lower()
            elif text_op == "collapse_spaces":
                out = out.str.replace(r"\s+", " ", regex=True)
        df = df.copy()
        df[column] = out
        return df, notes

    raise StepError(f"unsupported op '{op}'")  # unreachable: the Gate rejects first
