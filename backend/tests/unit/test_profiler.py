"""Unit tests for the deterministic profiler (Spec 02)."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from app.services.profiler import infer_column_type, profile_dataframe


def test_boolean_from_zero_one():
    assert infer_column_type(pd.Series([0, 1, 0, 1]))[0] == "boolean"


def test_boolean_from_bool_dtype():
    assert infer_column_type(pd.Series([True, False, True]))[0] == "boolean"


def test_datetime_from_iso_strings():
    s = pd.Series(["2024-01-01", "2024-02-01", "2024-03-01"])
    assert infer_column_type(s)[0] == "datetime"


def test_numeric_dtype():
    assert infer_column_type(pd.Series([1.5, 2.5, 3.0]))[0] == "numeric"


def test_numeric_from_numeric_strings():
    assert infer_column_type(pd.Series(["10", "20", "30"]))[0] == "numeric"


def test_id_like_near_unique_strings():
    s = pd.Series([f"id{i}" for i in range(20)])
    assert infer_column_type(s)[0] == "id_like"


def test_categorical_low_cardinality():
    s = pd.Series(["red", "blue", "red", "green", "blue", "red"])
    assert infer_column_type(s)[0] == "categorical"


def test_text_free_sentences():
    sentences = [f"sentence number {i} about topic {i % 7}" for i in range(100)]
    s = pd.Series(sentences * 2)  # 200 rows, 100 uniques -> not id_like, not categorical
    assert infer_column_type(s)[0] == "text"


def test_all_empty_column_flagged():
    col_type, flags = infer_column_type(pd.Series([None, None, None]))
    assert col_type == "text"
    assert "all_empty" in flags


def test_single_value_flagged():
    col_type, flags = infer_column_type(pd.Series(["same", "same", "same"]))
    assert col_type == "categorical"
    assert "single_value" in flags


def test_iqr_outlier_count():
    s = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 100])
    profile = _column(s)
    assert profile["outliers_iqr"] == 1
    assert profile["stats"]["max"] == 100.0


def _column(s: pd.Series) -> dict:
    df = pd.DataFrame({"col": s})
    return profile_dataframe("sid", df)["columns"][0]


def test_duplicate_rows_counted():
    df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
    profile = profile_dataframe("sid", df)
    assert profile["duplicate_rows"] == 1


def test_top_values_truncated_to_top_k():
    df = pd.DataFrame({"cat": [f"v{i % 30}" for i in range(300)]})
    profile = profile_dataframe("sid", df)
    assert len(profile["columns"][0]["top_values"]) == 10


def test_profile_is_json_serializable():
    df = pd.DataFrame(
        {
            "num": [1.0, 2.0, 3.0],
            "cat": ["a", "b", "a"],
            "empty": [None, None, None],
        }
    )
    profile = profile_dataframe("sid", df)
    text = json.dumps(profile, ensure_ascii=False, separators=(",", ":"))
    assert "session_id" in text


def test_top_k_capping_not_full_column_dump():
    df = pd.DataFrame({"secret": [f"v{i}" for i in range(100)]})
    profile = profile_dataframe("sid", df)
    text = json.dumps(profile)
    # Top-K cap: only 10 of the 100 distinct values appear — no full raw dump
    # (FR-PR-04 top-K + FR-PR-07 compact profile; design D2).
    assert "v99" not in text
    assert text.count('"value"') == 10


# --- M0 (Spec 02 FR-PR-10..12) ------------------------------------------------

from pathlib import Path  # noqa: E402

from app.services.profiler import llm_profile  # noqa: E402

SAMPLES = Path(__file__).resolve().parents[3] / "samples"


def test_pr_ac7_titanic_passenger_id_is_id_like():
    df = pd.read_csv(SAMPLES / "titanic.csv")
    types = {c["name"]: c["type"] for c in profile_dataframe("sid", df)["columns"]}
    assert types["PassengerId"] == "id_like"
    assert types["Pclass"] == "numeric"
    assert types["SibSp"] == "numeric"
    assert types["Survived"] == "boolean"


def test_pr_fr11_unique_integers_without_hint_stay_numeric_when_short():
    assert infer_column_type(pd.Series([3, 1, 2], name="count"))[0] == "numeric"


def test_pr_fr11_id_name_hint_with_unique_integers():
    assert infer_column_type(pd.Series([7, 3, 9], name="user_id"))[0] == "id_like"


def test_pr_fr11_monotonic_unique_integers_are_id_like():
    assert infer_column_type(pd.Series(range(1, 31), name="row"))[0] == "id_like"


def test_pr_ac8_comma_numbers_parsed_consistently():
    s = pd.Series(["1,234", "2,000", "3,500", "4,100"])
    col = _column(s)
    assert col["type"] == "numeric"
    assert col["stats"]["min"] == 1234.0
    assert col["stats"]["max"] == 4100.0


def test_pr_ac9_llm_profile_excludes_text_and_id_values():
    df = pd.DataFrame(
        {
            "uid": [f"user-{i:04d}" for i in range(120)],
            "note": [f"private note {i} for topic {i % 3}" for i in range(60)] * 2,  # text
            "colour": ["red", "blue"] * 60,
            "long_cat": ["x" * 60, "y"] * 60,
        }
    )
    full = profile_dataframe("sid", df)
    llm = llm_profile(full, target="colour")
    text = json.dumps(llm)
    assert "user-00" not in text
    assert "private note" not in text
    assert "red" in text  # categorical top values allowed
    cols = {c["name"]: c for c in llm["columns"]}
    assert "top_values" not in cols["uid"]
    assert cols["note"]["type"] == "text"
    assert "top_values" not in cols["note"]
    assert all(len(v["value"]) <= 40 for v in cols["long_cat"]["top_values"])
    assert llm["target"] == "colour"
    assert "session_id" not in llm


def test_pr_ac1_titanic_age_and_sex():
    df = pd.read_csv(SAMPLES / "titanic.csv")
    cols = {c["name"]: c for c in profile_dataframe("sid", df)["columns"]}
    assert cols["Age"]["type"] == "numeric"
    assert cols["Age"]["nulls"] == 177
    assert cols["Age"]["null_pct"] == 19.9
    assert cols["Sex"]["type"] == "categorical"
    assert {v["value"] for v in cols["Sex"]["top_values"]} == {"male", "female"}


# --- fix/profiler-unparseable (Spec 02 FR-PR-13) ------------------------------

def test_pr_ac10_unparseable_values_counted_apart_from_nulls():
    values = [str(i) for i in range(1, 31)] + [" ", " ", "n/a", None]
    df = pd.DataFrame({"amount": values, "clean": [1.5, 2.5] * 17})
    full = profile_dataframe("sid", df)
    cols = {c["name"]: c for c in full["columns"]}
    assert cols["amount"]["type"] == "numeric"
    assert cols["amount"]["unparseable"] == 3
    assert cols["amount"]["nulls"] == 1
    assert cols["clean"]["unparseable"] == 0
    assert full["issues"]["columns_with_unparseable"] == ["amount"]
    llm = {c["name"]: c for c in llm_profile(full)["columns"]}
    assert llm["amount"]["unparseable"] == 3
    assert "unparseable" not in llm["clean"]


def test_pr_ac10_telco_total_charges_has_11_unparseable():
    df = pd.read_csv(SAMPLES / "telco_churn.csv")
    cols = {c["name"]: c for c in profile_dataframe("sid", df)["columns"]}
    assert cols["TotalCharges"]["type"] == "numeric"
    assert cols["TotalCharges"]["unparseable"] == 11


def test_pr_ac10_llm_profile_unchanged_without_unparseable_values():
    llm = llm_profile(profile_dataframe("sid", pd.read_csv(SAMPLES / "titanic.csv")))
    assert "columns_with_unparseable" not in llm["issues"]
    assert all("unparseable" not in c for c in llm["columns"])


# --- exact copies of a column (Spec 02 FR-PR-14) ------------------------------

def _twins(rows=30):
    y = [float(i % 7) if i % 5 else None for i in range(rows)]
    return pd.DataFrame({"x": [i % 11 for i in range(rows)], "y": y, "field_c": y,
                         "one": ["B"] * rows, "same": ["B"] * rows,
                         "none": [None] * rows, "empty": [None] * rows})


def test_pr_ac11_identical_columns_list_each_other():
    cols = {c["name"]: c for c in profile_dataframe("sid", _twins())["columns"]}
    assert cols["y"]["identical_to"] == ["field_c"] and cols["field_c"]["identical_to"] == ["y"]
    assert [n for n, c in cols.items() if "identical_to" in c] == ["y", "field_c"]


@pytest.mark.parametrize("value", [99.0, None])
def test_pr_ac11_one_differing_cell_is_not_a_copy(value):
    df = _twins()
    df.loc[1, "field_c"] = value
    assert not any("identical_to" in c for c in profile_dataframe("sid", df)["columns"])


def test_pr_ac11_target_copy_is_flagged_for_the_planner_whatever_its_name():
    llm = llm_profile(profile_dataframe("sid", _twins()), target="y")
    flags = {c["name"]: c["flags"] for c in llm["columns"]}
    assert flags["field_c"] == ["target_copy"] and flags["y"] == [] and flags["x"] == []
    assert llm["issues"]["target_copies"] == ["field_c"]


def test_pr_ac11_llm_profile_does_not_change_the_stored_profile():
    full = profile_dataframe("sid", _twins())
    before = json.dumps(full)
    llm_profile(full, target="y")
    assert json.dumps(full) == before


@pytest.mark.parametrize("target", ["x", None])
def test_pr_ac11_llm_profile_is_unchanged_without_a_copy_of_the_target(target):
    llm = json.dumps(llm_profile(profile_dataframe("sid", _twins()), target=target))
    assert "target_cop" not in llm and "identical" not in llm
