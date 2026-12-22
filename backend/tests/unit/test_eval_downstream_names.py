"""Spec 10 AC-62: downstream utility with neutral names for the injected columns - offline."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.llm.fake import RuleBasedLLM
from eval import downstream

INJECTED = {"record_id": "field_a", "export_batch": "field_b", "label_copy": "field_c"}
NEUTRAL = ("neutral_names", "neutral_names_checked")
FLAG = '"target_copies": [\n   "field_c"\n  ]'
WITHOUT_LLM = ("clean", "raw", "baseline", "golden")


@pytest.fixture(scope="module")
def source():
    rng = np.random.default_rng(0)
    n = 200
    a, b, c = (rng.normal(size=n) for _ in range(3))
    city = rng.choice(["north", "south", "east"], size=n)
    signal = a + b + (city == "north") * 0.8 + rng.normal(scale=0.5, size=n)
    return pd.DataFrame({"a": a, "b": b, "c": c, "city": city, "label": np.where(signal > 0, "yes", "no")})


class Recorder(RuleBasedLLM):
    """Plans like the offline stand-in, under any model name, and keeps the prompts."""

    def __init__(self, model="recorder"):
        self.model, self.prompts = model, []

    def generate_json(self, *, system, prompt):
        self.prompts.append(prompt)
        return super().generate_json(system=system, prompt=prompt)


@pytest.fixture(scope="module")
def suites(source):
    """One small run per mode, with one model only for speed: {ablation: (report, prompts)}."""
    out = {}
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(downstream.analyst.MODELS, "classification", ["logistic_regression"])
        for ablation in (None, *NEUTRAL):
            llm = Recorder()
            option = {"ablation": ablation} if ablation else {}
            report = downstream.run_suite([downstream.SourceData("toy", source, "label", None)], llm,
                                          seeds=[1], scenarios=["full", "no_leak"], **option)
            out[ablation] = report, llm.prompts
    return out


@pytest.mark.parametrize("scenario", downstream.SCENARIOS)
@pytest.mark.parametrize("ablation", NEUTRAL)
def test_nfr_ac62_training_data_test_rows_and_truth_are_renamed(source, scenario, ablation):
    telling = downstream.prepare(source, "label", seed=1, scenario=scenario)
    neutral = downstream.prepare(source, "label", seed=1, scenario=scenario, ablation=ablation)
    for old, new in ((telling.train, neutral.train), (telling.test, neutral.test)):
        pd.testing.assert_frame_equal(new, old.rename(columns=INJECTED))
    pd.testing.assert_frame_equal(neutral.clean_train, telling.clean_train)
    assert neutral.test["field_a"].isna().all() and ("field_c" in neutral.test) == (scenario == "full")
    expected = [(e["op"], INJECTED.get(e["column"], e["column"])) for e in telling.golden["expected"]]
    assert [(e["op"], e["column"]) for e in neutral.golden["expected"]] == expected


def test_nfr_ac62_arms_without_an_llm_score_the_same_with_neutral_names(suites):
    telling, neutral = suites[None][0], suites["neutral_names"][0]
    for old, new in zip(telling["runs"], neutral["runs"], strict=True):
        for arm in WITHOUT_LLM:
            assert old["arms"][arm]["status"] == "ok"
            assert new["arms"][arm] == old["arms"][arm], arm


def test_nfr_ac62_prompt_differs_from_the_default_in_the_names_only(suites):
    default, neutral = suites[None][1], suites["neutral_names"][1]
    assert len(default) == len(neutral) == 2
    for old, new in zip(default, neutral, strict=True):
        assert "field_a" in new and not any(name in new for name in INJECTED) and "_copy" not in new
        for name, replacement in INJECTED.items():
            old = old.replace(f'"{name}"', f'"{replacement}"')
        assert new == old
    assert "field_c" in neutral[0] and "target_cop" not in neutral[0]


def test_nfr_ac62_default_run_is_untouched(suites):
    report, prompts = suites[None]
    assert "ablation" not in report and "blation" not in downstream.to_markdown(report)
    assert "label_copy" in prompts[0]
    assert all("record_id" in p and "field_" not in p and "target_cop" not in p for p in prompts)


def test_nfr_ac62_checked_run_flags_the_copy_and_the_recipe_drops_it(source, suites):
    report, prompts = suites["neutral_names_checked"]
    plain, plain_prompts = suites["neutral_names"]
    assert FLAG in prompts[0] and "label_copy" not in prompts[0]
    assert prompts[1] == plain_prompts[1]  # no_leak: nothing to flag
    old, new = plain["runs"][0]["arms"], report["runs"][0]["arms"]
    assert old["baseline"]["optimism"] > new["baseline"]["optimism"]  # the leak is gone
    assert new["baseline"]["test"] > old["baseline"]["test"]
    assert all(new[arm] == old[arm] for arm in ("clean", "raw", "golden"))


def test_nfr_ac62_report_and_file_names_carry_the_ablation(suites, tmp_path):
    for ablation in NEUTRAL:
        report = suites[ablation][0]
        json_path, md_path = downstream.write_results(report, tmp_path)
        assert json_path.name == f"downstream-live-{ablation}.json"
        assert json.loads(json_path.read_text(encoding="utf-8"))["ablation"] == ablation
        text = md_path.read_text(encoding="utf-8")
        assert f"`{ablation}`" in text and "`field_a`" in text
    assert "copy check" in text


def test_nfr_ac62_unknown_ablation_is_refused(source):
    with pytest.raises(ValueError, match="no_gate"):
        downstream.prepare(source, "label", seed=1, scenario="full", ablation="no_gate")


@pytest.mark.parametrize("ablation", [None, *NEUTRAL])
@pytest.mark.parametrize(("options", "model", "stem"), [
    ([], None, "downstream-offline"),
    (["--live"], "gemini-test", "downstream-live"),
    (["--live", "--provider", "ollama", "--model", "qwen:14b"], "qwen:14b", "downstream-live-qwen-14b"),
])
def test_nfr_ac62_command_line_never_overwrites_another_result(source, tmp_path, monkeypatch, options, model,
                                                               stem, ablation):
    monkeypatch.setattr(downstream.provider, "live_llm", lambda args: Recorder(model))
    monkeypatch.setattr(downstream, "load_sources",
                        lambda only: [downstream.SourceData("toy", source, "label", None)])
    monkeypatch.setattr(downstream, "evaluate", lambda *args, **kwargs: {
        "status": "ok", "cv": 0.5, "test": 0.5, "optimism": 0.0})
    extra = ["--ablation", ablation] if ablation else []
    assert downstream.main([*options, *extra, "--seeds", "1", "--out", str(tmp_path)]) == 0
    name = f"{stem}-{ablation}" if ablation else stem
    assert sorted(p.name for p in tmp_path.iterdir()) == [f"{name}.json", f"{name}.md"]
    report = json.loads((tmp_path / f"{name}.json").read_text(encoding="utf-8"))
    assert report.get("ablation") == ablation
