"""Reporter helpers (Spec 08)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.services.profiler import profile_dataframe
from app.services.reporter import _issues

SAMPLES = Path(__file__).resolve().parents[3] / "samples"


def test_rp_ac13_issues_list_unreadable_values():
    profile = profile_dataframe("sid", pd.read_csv(SAMPLES / "telco_churn.csv"))
    assert "TotalCharges: 11 values are not numbers." in _issues(profile)


def test_rp_ac13_no_unreadable_line_for_clean_columns():
    profile = profile_dataframe("sid", pd.read_csv(SAMPLES / "titanic.csv"))
    assert not any("not numbers" in issue for issue in _issues(profile))


def test_rp_ac17_identical_columns_are_listed_once():
    df = pd.DataFrame({"a": [1, 2, 3, 3], "b": [1, 2, 3, 3], "c": [4, 4, 5, 6]})
    profile = profile_dataframe("sid", df)
    assert [i for i in _issues(profile) if "identical" in i] == ["a and b: identical in every row."]


def test_rp_ac17_no_line_without_identical_columns():
    profile = profile_dataframe("sid", pd.read_csv(SAMPLES / "titanic.csv"))
    assert not any("identical" in issue for issue in _issues(profile))
