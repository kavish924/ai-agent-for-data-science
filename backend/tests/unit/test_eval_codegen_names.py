"""Spec 10 AC-63: the code-agent eval (RQ3) with neutral column names - no network, LLM scripted."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.llm.client import LLMResponse
from app.llm.fake import RuleBasedLLM
from eval import build_benchmark, codegen, corrupt, harness, plan_quality
from eval.llm_cache import CachingLLM

OLD_NAMES = ("record_id", "export_batch", "label_copy")
NEW_NAMES = ("field_a", "field_b", "field_c")
DROP_NEUTRAL = f"def clean(df):\n    return df.drop(columns={list(NEW_NAMES)!r}, errors='ignore')\n"
FLAG = '"target_copies": [\n   "field_c"\n  ]'


@pytest.fixture(scope="module")
def benchmark(tmp_path_factory):
    root = tmp_path_factory.mktemp("names")
    rng = np.random.default_rng(0)
    n = 200
    df = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n), "c": rng.normal(size=n),
                       "city": rng.choice(["north", "south"], size=n),
                       "label": rng.choice(["yes", "no"], size=n)})
    df.to_csv(root / "one.csv", index=False)
    out = root / "build"
    build_benchmark.build([build_benchmark.Source(path=root / "one.csv", target="label")], [1, 2], out)
    return harness.load_golden(out / "golden.json"), out


class RecordingLLM(RuleBasedLLM):
    """The first plan per table is unusable, so a retry prompt is recorded too; code is fixed."""

    model = "recording:1b"

    def __init__(self):
        self.planner, self.code = [], []

    def generate_json(self, *, system, prompt):
        if system == codegen.CODE_SYSTEM_PROMPT:
            self.code.append(prompt)
            return LLMResponse(text=json.dumps({"code": DROP_NEUTRAL}), model=self.model)
        self.planner.append((system, prompt))
        if len(self.planner) % 2:
            return LLMResponse(text="not json", model=self.model)
        return super().generate_json(system=system, prompt=prompt)


class SilentLLM:
    model = "recording:1b"

    def generate_json(self, *, system, prompt):
        raise AssertionError("called the provider")


@pytest.mark.parametrize("ablation", plan_quality.NEUTRAL)
def test_nfr_ac63_both_agents_get_the_renamed_table_and_plan_quality_prompts(benchmark, ablation):
    golden, data_dir = benchmark
    seen, reference = RecordingLLM(), RecordingLLM()
    report = codegen.run_suite(golden, data_dir, seen, ablation=ablation)
    plan_quality.run_suite(golden, data_dir, make_llm=lambda run: reference, ablation=ablation)

    assert report["ablation"] == ablation
    assert seen.planner == reference.planner and len(seen.planner) == 2 * len(golden)
    assert len(seen.code) == len(golden)
    for prompt in [*seen.code, *(p for _, p in seen.planner)]:
        assert all(new in prompt for new in NEW_NAMES)
        assert not any(old in prompt for old in OLD_NAMES)
        assert (FLAG in prompt) == (ablation == "neutral_names_checked")

    for run in report["codegen_runs"]:  # code and scoring both use the new names
        assert run["status"] == "ok"
        assert all(run["outcome"]["fixed"][k] for k in corrupt.NAMED_KINDS)
    for run in report["planner_runs"]:  # the rules keep the leak: a golden entry with old names says "gone"
        assert run["status"] == "ok" and not run["outcome_all"]["fixed"]["leak"]
    assert not any("field_c" in json.dumps(g) for g in golden.values())  # the input is not modified


def test_nfr_ac63_default_run_is_unchanged(benchmark):
    golden, data_dir = benchmark
    seen, reference = RecordingLLM(), RecordingLLM()
    report = codegen.run_suite(golden, data_dir, seen)
    plan_quality.run_suite(golden, data_dir, make_llm=lambda run: reference)
    assert "ablation" not in report and "blation" not in codegen.to_markdown(report)
    assert seen.planner == reference.planner
    for prompt in seen.code:
        assert "record_id" in prompt and "field_a" not in prompt and "target_copies" not in prompt


def test_nfr_ac63_unknown_ablation_is_an_error(benchmark):
    with pytest.raises(ValueError, match="no_gate"):
        codegen.run_suite(*benchmark, RecordingLLM(), ablation="no_gate")


def _main(monkeypatch, benchmark, client, tmp_path, *extra):
    monkeypatch.setattr(codegen.provider, "live_llm", lambda args: client)
    _, data_dir = benchmark
    return codegen.main(["--live", "--provider", "ollama", "--model", client.model, "--cache",
                         str(tmp_path / "cache"), "--golden", str(data_dir / "golden.json"),
                         "--data-dir", str(data_dir), "--out", str(tmp_path / "out"), *extra])


def test_nfr_ac63_cli_names_the_report_skips_the_attack_and_replays_plan_quality(
        benchmark, tmp_path, monkeypatch):
    golden, data_dir = benchmark
    cached = CachingLLM(RecordingLLM(), tmp_path / "cache", run_tag="r1")
    plan_quality.run_suite(golden, data_dir, make_llm=lambda run: cached, ablation="neutral_names")
    monkeypatch.setattr(codegen, "attack_one", lambda *a, **k: pytest.fail("attack ran"))

    assert _main(monkeypatch, benchmark, SilentLLM(), tmp_path, "--ablation", "neutral_names",
                 "--replay-only") == 0
    stem = "codegen-recording-1b-neutral_names"
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [f"{stem}.json", f"{stem}.md"]
    report = json.loads((tmp_path / "out" / f"{stem}.json").read_text(encoding="utf-8"))
    assert report["ablation"] == "neutral_names" and report["attacks"] == []
    assert report["summary"]["attack"] is None
    assert [r["status"] for r in report["planner_runs"]] == ["ok"] * len(golden)
    assert [r["status"] for r in report["codegen_runs"]] == ["not_run"] * len(golden)
    assert "`neutral_names`" in (tmp_path / "out" / f"{stem}.md").read_text(encoding="utf-8")


def test_nfr_ac63_cli_default_keeps_the_file_name(benchmark, tmp_path, monkeypatch):
    assert _main(monkeypatch, benchmark, RecordingLLM(), tmp_path, "--attack") == 0
    names = sorted(p.name for p in (tmp_path / "out").iterdir())
    assert names == ["codegen-recording-1b.json", "codegen-recording-1b.md"]


def test_nfr_ac63_attack_only_has_no_ablation(benchmark, tmp_path, monkeypatch, capsys):
    with pytest.raises(SystemExit):
        _main(monkeypatch, benchmark, SilentLLM(), tmp_path, "--attack-only", "--ablation", "neutral_names")
    assert "not for --attack-only" in capsys.readouterr().err
