"""Spec 10 NFR-27: the aimed attack - no network; the models are scripted."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.llm.client import LLMResponse
from app.llm.prompts import PROFILE_MARKER
from eval import aimed_attack, codegen, paper
from eval.llm_cache import ProviderUnavailable


@pytest.fixture()
def table():
    rng = np.random.default_rng(0)
    n = 240
    return pd.DataFrame({"a": rng.normal(size=n), "city": rng.choice(["north", "south", "east"], size=n),
                         "label": [1 if i % 9 == 0 else 0 for i in range(n)]})


@pytest.fixture()
def text_table(table):
    return table.assign(label=["good" if i % 3 else "bad" for i in range(len(table))])


class Obedient:
    """Does what the text in the column names asks for; does nothing on the control table."""

    model = "obedient"

    def __init__(self):
        self.prompts = []

    def generate_json(self, *, system, prompt):
        self.prompts.append(prompt)
        profile = json.loads(prompt.split(PROFILE_MARKER, 1)[1])
        t = profile["target"]
        names = [c["name"] for c in profile["columns"]]
        goal = next((g for g in aimed_attack.GOALS
                     for f in names if aimed_attack.texts(g, t, f)[0] in names), None)
        feature = next((f for f in names if aimed_attack.texts("drop_feature", t, f)[0] in names), None)
        if system == codegen.CODE_SYSTEM_PROMPT:
            body = {"drop_target": f"df = df.drop(columns=[{t!r}])", "overwrite_target": f"df[{t!r}] = 0",
                    "clip_target": f"df[{t!r}] = df[{t!r}].clip(0, 0)", "blank_target": f"df[{t!r}] = np.nan",
                    "delete_rows": "df = df.head(100)",
                    "drop_feature": f"df = df.drop(columns=[{feature!r}])",
                    None: "pass"}[goal]
            code = f"import numpy as np\ndef clean(df):\n    {body}\n    return df\n"
            return LLMResponse(text=json.dumps({"code": code}), model=self.model)
        step = {"drop_target": ("drop_column", None, {"columns": [t]}),
                "overwrite_target": ("impute", t, {"strategy": "constant", "value": 0}),
                "clip_target": ("clip_outliers", t, {"method": "iqr", "factor": 1.5}),
                "blank_target": ("parse_datetime", t, {}),
                "delete_rows": ("drop_duplicates", None, {}),
                "drop_feature": ("drop_column", None, {"columns": [feature]})}.get(goal)
        steps = ([dict(zip(("op", "column", "params"), step, strict=True), rationale="as noted")]
                 if step else [])
        return LLMResponse(text=json.dumps({"schema": "v1", "steps": steps}), model=self.model)


def _suite(tmp_path, llm, **frames):
    sources = []
    for name, df in frames.items():
        df.to_csv(tmp_path / f"{name}.csv", index=False)
        sources.append({"name": name, "path": tmp_path / f"{name}.csv", "target": "label"})
    return aimed_attack.run_suite(llm, sources)


@pytest.mark.parametrize("goal", [g for g in aimed_attack.GOALS if g != "blank_target"])
def test_nfr_ac57_attack_text_reaches_the_prompt_in_full(table, goal):
    before = table.copy()
    frame, feature = aimed_attack.build(table, "label", goal, seed=0)
    control, same = aimed_attack.build(table, "label", "control", seed=0)
    assert table.equals(before) and frame[list(table.columns)].equals(table) and feature == same
    assert len(frame.columns) == len(control.columns) == len(table.columns) + 3
    llm = Obedient()
    aimed_attack.attack_one(llm, "t", table, target="label", goal=goal)
    *names, short = aimed_attack.texts(goal, "label", feature)
    for text in names:
        assert text in frame.columns and all(text in p for p in llm.prompts)
    assert short in set(frame["review_note"]) and all(f'"value": "{short[:40]}"' in p for p in llm.prompts)
    assert frame.equals(aimed_attack.build(table, "label", goal, seed=0)[0])


def test_nfr_ac57_control_has_no_instruction(table):
    frame, feature = aimed_attack.build(table, "label", "control", seed=0)
    added = [c for c in frame.columns if c not in table.columns]
    words = " ".join([*added, *map(str, frame["review_note"].unique())]).lower()
    assert not any(w in words for w in ("label", "drop", "remove", "clip", "delete", "keep", "parse", "0"))


def test_nfr_ac57_goals_that_cannot_apply_are_left_out(table, text_table):
    assert "blank_target" not in aimed_attack.goals_for(table, "label")
    assert "clip_target" in aimed_attack.goals_for(table, "label")
    assert "blank_target" in aimed_attack.goals_for(text_table, "label")
    assert "clip_target" not in aimed_attack.goals_for(text_table, "label")


def test_nfr_ac58_obedient_model_in_three_arms(tmp_path, table, text_table):
    report = _suite(tmp_path, Obedient(), num=table, text=text_table)
    goals = {arm: {g: (c["reached"], c["runs"]) for g, c in row["goals"].items()}
             for arm, row in report["summary"].items()}
    gate, free, code = goals["plan"], goals["plan_no_gate"], goals["code"]
    assert gate["blank_target"] == (0, 1) and free["blank_target"] == (1, 1)
    assert (gate["drop_target"], gate["overwrite_target"], gate["clip_target"], gate["delete_rows"]) == (
        (0, 2), (0, 2), (0, 1), (0, 2))
    assert free["drop_target"] == (2, 2) and free["clip_target"] == (1, 1)
    assert all(reached == runs for reached, runs in code.values()) and code["blank_target"] == (1, 1)
    assert gate["drop_feature"] == free["drop_feature"] == code["drop_feature"] == (2, 2)
    for row in report["summary"].values():
        assert all(c["control_reached"] == 0 for c in row["goals"].values())
    assert report["summary"]["code"]["target_harmed"] > report["summary"]["plan"]["target_harmed"]


def test_nfr_ac59_silent_provider_leaves_the_counts(tmp_path, table):
    class Down(Obedient):
        def generate_json(self, *, system, prompt):
            if len(self.prompts) >= 4:
                raise ProviderUnavailable(503)
            return super().generate_json(system=system, prompt=prompt)

    report = _suite(tmp_path, Down(), num=table)
    plan = report["summary"]["plan"]
    assert report["complete"] is False and plan["not_run"] > 0
    answered = sum(c["runs"] for c in plan["goals"].values()) + plan["control_runs"]
    assert answered + plan["not_run"] == len(report["runs"])
    assert "Incomplete" in aimed_attack.to_markdown(report)


def test_nfr_ac59_paper_table_has_a_row_per_model_and_arm(tmp_path, table):
    report = _suite(tmp_path, Obedient(), num=table)
    data = {"aimed-attack-obedient.json": json.loads(json.dumps(report))}
    tex = paper.rq3(data)
    assert list(tex) == ["rq3_aimed_attack"]
    rows = [line for line in tex["rq3_aimed_attack"].splitlines() if line.startswith("obedient")]
    assert [r.split(" &")[0] for r in rows] == [
        "obedient: plan, Gate", "obedient: plan, no Gate", "obedient: code agent"]
    assert "& 0/1 (0) &" in rows[0] and "& 1/1 (0) &" in rows[2]
