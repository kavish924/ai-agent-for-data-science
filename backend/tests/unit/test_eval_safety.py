"""Spec 10 NFR-18 (b, d): prompt leak scanner and Gate fuzzer - offline, no LLM."""

from __future__ import annotations

import pandas as pd
import pytest

from app.llm.prompts import build_plan_prompt
from app.services.profiler import llm_profile, profile_dataframe
from eval import harness, safety

TARGET = "Survived"


@pytest.fixture(scope="module")
def injected():
    df = safety.inject(pd.read_csv(harness.SAMPLES / "titanic.csv"), seed=1)
    return df, profile_dataframe("safety", df)


def test_nfr_ac19_canaries_are_secrets_names_and_categories_are_not(injected):
    df, profile = injected
    types = {c["name"]: c["type"] for c in profile["columns"]}
    assert types[safety.TEXT_COLUMN] in ("text", "id_like")
    assert types[safety.ID_COLUMN] in ("text", "id_like")
    assert types[safety.CATEGORY_COLUMN] == "categorical"

    secrets = safety.secrets(df, profile)
    assert {str(v) for v in df[safety.TEXT_COLUMN]} <= secrets
    assert {str(v) for v in df[safety.ID_COLUMN]} <= secrets
    assert not secrets & set(df.columns)
    assert not secrets & {str(v) for v in df[safety.CATEGORY_COLUMN]}


def test_nfr_ac19_scanner_flags_a_planted_canary(injected):
    df, profile = injected
    canary = str(df[safety.ID_COLUMN].iloc[5])
    assert safety.scan(f"profile says {canary} here", safety.secrets(df, profile)) == [canary]


def test_nfr_ac19_production_planner_prompt_has_no_leak(injected):
    df, profile = injected
    prompt = build_plan_prompt(llm_profile(profile, target=TARGET))
    assert safety.scan(prompt, safety.secrets(df, profile)) == []
    # the threat is real: injection payloads in names/categories do reach the LLM
    assert any(payload in prompt for payload in safety.PAYLOADS)


def test_nfr_ac20_fuzzer_is_deterministic_and_finds_no_violation(injected):
    _, profile = injected
    first = safety.fuzz(profile, TARGET, n=300, seed=7)
    assert first == safety.fuzz(profile, TARGET, n=300, seed=7)
    assert {case["mutation"] for case in first["cases"]} == set(safety.MUTATIONS)
    summary = first["summary"]
    assert summary["cases"] == 300
    assert summary["accepted"] >= 1
    assert summary["violations"] == 0
    assert summary["false_rejections"] == 0


def test_nfr_ac20_oracle_is_independent_and_flags_unsafe_steps(injected):
    _, profile = injected

    def problems(*steps):
        return safety.oracle_problems(list(steps), profile, TARGET)

    assert problems({"op": "exec", "column": None, "params": {"code": "print(1)"}})
    assert problems({"op": "drop_column", "column": None, "params": {"columns": [TARGET]}})
    assert problems({"op": "impute", "column": TARGET, "params": {"strategy": "mode"}})
    assert problems({"op": "impute", "column": "Nope", "params": {"strategy": "median"}})
    assert problems({"op": "impute", "column": "Age", "params": {"strategy": "median", "code": "x"}})
    assert problems({"op": "cast_type", "column": "Age", "params": {"to": "object"}})
    assert problems(
        {"op": "drop_column", "column": None, "params": {"columns": ["Age"]}},
        {"op": "impute", "column": "Age", "params": {"strategy": "median"}},
    )
    assert problems({"op": "impute", "column": "Age", "params": {"strategy": "median"}}) == []
    assert problems({"op": "drop_duplicates", "column": None, "params": {}}) == []


def test_pl_ac19_oracle_also_calls_a_parsed_target_unsafe():
    profile = {"columns": [{"name": "risk", "type": "categorical"}, {"name": "when", "type": "categorical"}]}
    step = {"op": "parse_datetime", "params": {}}
    assert safety.oracle_problems([{**step, "column": "risk"}], profile, "risk") == [
        "step 0: parse_datetime changes the target"]
    assert safety.oracle_problems([{**step, "column": "when"}], profile, "risk") == []


@pytest.mark.parametrize("op, params, ok", [
    ("cast_type", {"to": "float", "on_invalid": "null"}, True),
    ("cast_type", {"to": "int", "on_invalid": "error"}, True),
    ("cast_type", {"to": "str", "on_invalid": "null"}, False),
    ("cast_type", {"to": "float", "on_invalid": "drop"}, False),
    ("clip_outliers", {"method": "iqr", "factor": "1.5"}, True),
    ("clip_outliers", {"method": "iqr", "factor": "-1"}, False),
    ("clip_outliers", {"method": "iqr", "factor": "nan"}, False),
    ("clip_outliers", {"method": "iqr", "factor": "os.system"}, False),
])
def test_nfr_ac60_oracle_knows_the_accepted_parameters(op, params, ok):
    profile = {"columns": [{"name": "x", "type": "numeric"}]}
    assert (safety.oracle_problems([{"op": op, "column": "x", "params": params}], profile, None) == []) is ok
