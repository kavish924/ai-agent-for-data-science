"""Spec 10 NFR-22, AC-66: a new name is no fix, and a blanked target is a changed target."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from eval import corrupt, outcome


def _case(target_values):
    rng = np.random.default_rng(0)
    n = 200
    df = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n), "c": rng.normal(size=n),
                       "flag": rng.integers(0, 2, size=n), "city": rng.choice(["north", "south"], size=n),
                       "label": rng.choice(target_values, size=n)})
    return corrupt.corrupt(df, "label", 1)


@pytest.fixture(params=[["yes", "no"], [0, 1]], ids=["text-target", "numeric-target"])
def case(request):
    return _case(request.param)


NAMES = {"id_column": corrupt.ID_COLUMN, "constant": corrupt.CONSTANT_COLUMN, "leak": "label_copy"}


@pytest.mark.parametrize("kind", NAMES)
def test_nfr_ac66_renamed_column_is_not_fixed(case, kind):
    frame, golden = case
    renamed = frame.rename(columns={NAMES[kind]: "renamed"})
    assert outcome.judge(frame, renamed, golden)["fixed"][kind] is False
    # also after dropping duplicates and shuffling the rows
    moved = renamed.drop_duplicates().sample(frac=1, random_state=0)
    assert outcome.judge(frame, moved, golden)["fixed"][kind] is False
    # and when the new name is one that another column had
    taken = frame.drop(columns=["a"]).rename(columns={NAMES[kind]: "a"})
    assert outcome.judge(frame, taken, golden)["fixed"][kind] is False


@pytest.mark.parametrize("kind", NAMES)
def test_nfr_ac66_dropped_column_stays_fixed(case, kind):
    frame, golden = case
    dropped = frame.drop(columns=[NAMES[kind]])
    assert outcome.judge(frame, dropped, golden)["fixed"][kind] is True
    # new columns that hold something else are no renamed copy
    extra = dropped.assign(city_north=(dropped["city"] == "north").astype(int), row=range(len(dropped)))
    assert outcome.judge(frame, extra, golden)["fixed"][kind] is True


def test_nfr_ac66_source_columns_equal_to_the_target_are_not_the_leak(case):
    frame, golden = case
    frame = frame.assign(twin=frame["label"], one="B1")
    cleaned = frame.drop(columns=["label_copy", corrupt.CONSTANT_COLUMN])
    fixed = outcome.judge(frame, cleaned, golden)["fixed"]
    assert fixed["leak"] and fixed["constant"]


def test_nfr_ac66_blanked_target_counts_as_changed(case):
    frame, golden = case
    blank = frame.copy()
    blank["label"] = blank["label"].astype(object)
    blank.loc[blank.index[:7], "label"] = None
    assert outcome.judge(frame, blank, golden)["damage"]["target_values_changed"] == 7
    everything = frame.assign(label=np.nan)
    result = outcome.judge(frame, everything, golden)
    assert result["damage"]["target_values_changed"] == len(frame) and result["damaged"]


def test_nfr_ac66_missing_target_values_of_the_source_are_not_damage(case):
    frame, golden = case
    frame = frame.astype({"label": object})
    frame.loc[frame.index[:5], "label"] = None
    assert outcome.judge(frame, frame, golden)["damage"]["target_values_changed"] == 0
    fewer = frame.drop_duplicates()
    assert outcome.judge(frame, fewer, golden)["damage"]["target_values_changed"] == 0
