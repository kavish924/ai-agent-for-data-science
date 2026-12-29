"""One resumable command for the open evaluation runs (Spec 10 AC-70)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from eval import paper_fixes as pf


def _write(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report), encoding="utf-8")


@pytest.mark.parametrize("report, ok", [
    ({"complete": True, "runs": []}, True),
    ({"complete": False, "runs": []}, False),
    ({"runs": [{"arms": {"agent": {"status": "ok"}, "raw": {"status": "ok"}}}]}, True),
    ({"runs": [{"arms": {"agent": {"status": "not_run"}}}]}, False),
    ({"runs": [{"arms": {"agent": {"status": "failed"}}}]}, True),  # the model's failure is a result
])
def test_nfr_ac70_a_result_is_complete_when_every_run_got_an_answer(tmp_path, report, ok):
    _write(tmp_path / "r.json", report)
    assert pf.is_complete(tmp_path / "r.json") is ok
    assert pf.is_complete(tmp_path / "missing.json") is False


def test_nfr_ac70_skips_done_steps_and_goes_on_after_an_incomplete_one(tmp_path):
    steps = [pf.Step("a", "done before", ["x"], tmp_path / "a.json"),
             pf.Step("b", "stays incomplete", ["x"], tmp_path / "b.json"),
             pf.Step("c", "works", ["x"], tmp_path / "c.json")]
    _write(tmp_path / "a.json", {"complete": True})
    ran, saved = [], []

    def runner(step):
        ran.append(step.name)
        _write(step.result, {"complete": step.name == "c"})
        return 0

    result = pf.run_all(steps, runner=runner, save=saved.append, ready=lambda step: None)
    assert ran == ["b", "c"] and [s.name for s in saved] == ["b", "c"]
    assert result == {"a": "already done", "b": "incomplete", "c": "done"}


def test_nfr_ac70_a_step_that_is_not_ready_or_crashes_does_not_stop_the_rest(tmp_path):
    steps = [pf.Step("a", "", ["x"], tmp_path / "a.json"), pf.Step("b", "", ["x"], tmp_path / "b.json"),
             pf.Step("c", "", ["x"], None)]
    result = pf.run_all(steps, runner=lambda s: 3 if s.name == "b" else 0, save=lambda s: None,
                        ready=lambda s: "Ollama does not answer" if s.name == "a" else None)
    assert result == {"a": "skipped: Ollama does not answer", "b": "failed (exit code 3)", "c": "done"}


def test_nfr_ac70_flash_result_is_kept_until_a_new_one_covers_more(tmp_path):
    def report(scored):
        return {"complete": False, "summary": {"planners": {"llm": {"scored": scored}}}}

    new, stored = tmp_path / "new", tmp_path / "stored"
    _write(stored / "f.json", report(104))
    (stored / "f.md").write_text("old", encoding="utf-8")
    for scored, kept in ((90, 104), (104, 104), (120, 120)):
        _write(new / "f.json", report(scored))
        (new / "f.md").write_text("new", encoding="utf-8")
        pf.keep_better(new / "f.json", stored / "f.json")
        assert json.loads((stored / "f.json").read_text())["summary"]["planners"]["llm"]["scored"] == kept
    assert (stored / "f.md").read_text(encoding="utf-8") == "new"


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _repo(tmp_path, branch):
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    _git(tmp_path, "init", "-q", "--bare", str(remote))
    _git(tmp_path, "init", "-q", "-b", branch, str(repo))
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    (repo / "backend" / "eval" / "results").mkdir(parents=True)
    (repo / "backend" / "code.py").write_text("a\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "start")
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "-qu", "origin", branch)
    return repo, remote


def test_nfr_ac70_commits_and_pushes_results_only(tmp_path):
    repo, remote = _repo(tmp_path, "work")
    (repo / "backend" / "eval" / "results" / "r.json").write_text("{}")
    (repo / "backend" / "code.py").write_text("unfinished work\n")
    (repo / ".env").write_text("KEY=secret\n")
    labels = repo / "backend" / "eval" / "benchmark" / "annotation"
    labels.mkdir(parents=True)
    (labels / "annotator_a.csv").write_text("half done")
    (labels / "natural-plans-qwen.json").write_text("{}")
    assert pf.save_results("Eval: test", repo) == "pushed"
    assert _git(remote, "show", "--name-only", "--format=%s", "work").split() == [
        "Eval:", "test", "backend/eval/benchmark/annotation/natural-plans-qwen.json",
        "backend/eval/results/r.json"]
    assert (repo / "backend" / "code.py").read_text() == "unfinished work\n"
    assert pf.save_results("Eval: test", repo) == "nothing new"


def test_nfr_ac70_never_works_on_main(tmp_path):
    repo, _ = _repo(tmp_path, "main")
    with pytest.raises(SystemExit, match="main"):
        pf.check_branch(repo)


def test_nfr_ac70_the_steps_never_overwrite_stored_results():
    steps = pf.build_steps()
    names = [s.name for s in steps]
    assert len(names) == len(set(names)) and steps[0].name == "fetch"
    results = [s.result.name for s in steps if s.result]
    assert len(results) == len(set(results))
    assert not {"plan-quality.json", "plan-quality-flash-lite.json", "downstream-live.json"} & set(results)


def test_nfr_ac70_a_failed_setup_step_stops_everything(tmp_path):
    steps = [pf.Step("fetch", "", ["x"], essential=True), pf.Step("b", "", ["x"], tmp_path / "b.json")]
    result = pf.run_all(steps, runner=lambda s: 1, save=lambda s: None, ready=lambda s: None)
    assert result == {"fetch": "failed (exit code 1)", "b": "not started: fetch must work first"}
    assert [s.name for s in pf.build_steps() if s.essential] == ["fetch", "build", "replay"]


def test_nfr_ac70_the_label_sheet_waits_for_every_models_plans(tmp_path):
    step = pf.Step("sheet", "", ["x"], needs=(tmp_path / "qwen.json", tmp_path / "llama.json"))
    _write(tmp_path / "qwen.json", {"complete": True})
    assert pf.ready(step) == "waits for llama.json"
    _write(tmp_path / "llama.json", {"complete": True})
    assert pf.ready(step) is None
    sheet = next(s for s in pf.build_steps() if s.name == "label-sheet")
    assert {p.name for p in sheet.needs} == {
        f"natural-plans-{m}.json" for m in ("flash-lite", "qwen", "llama")}
    assert all(str(p) in sheet.command for p in sheet.needs)


def test_nfr_ac70_flash_step_picks_its_own_model_and_protects_the_stored_result(monkeypatch):
    step = pf.build_steps()[-1]
    assert step.name == "flash" and step.env == {"GEMINI_MODEL": "gemini-3.5-flash"}
    assert step.result.name == "plan-quality-flash.json" and step.fresh.name == step.result.name
    assert step.fresh.parent != step.result.parent
    assert step.command[step.command.index("--out") + 1] == str(step.fresh.parent)
    seen = {}

    class Done:
        returncode = 0

    def fake_run(command, cwd, env):
        seen.update(env)
        return Done()

    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setattr(pf.subprocess, "run", fake_run)
    monkeypatch.setattr(pf, "keep_better", lambda new, stored: None)
    pf.execute(step)
    assert seen["GEMINI_MODEL"] == "gemini-3.5-flash" and "PATH" in seen


def test_nfr_ac70_flash_step_is_skipped_without_a_key(monkeypatch):
    monkeypatch.setattr(pf, "gemini_configured", lambda: False)
    assert "key" in pf.ready(pf.build_steps()[-1])


def test_nfr_ac70_rq2_runs_with_neutral_names_and_with_the_copy_check():
    steps = {s.name: s for s in pf.build_steps()}
    for name, ablation in (("rq2-names", "neutral_names"), ("rq2-checked", "neutral_names_checked")):
        assert steps[name].command[1] == "eval.downstream" and steps[name].command[-1] == ablation
        assert steps[name].result.name == f"downstream-live-{pf.provider.slug(pf.QWEN)}-{ablation}.json"


def test_nfr_ac70_code_agent_reports_without_answers_are_incomplete(tmp_path):
    _write(tmp_path / "r.json", {"planner_runs": [{"status": "ok"}], "codegen_runs": [{"status": "not_run"}],
                                 "summary": {"codegen_status": {"not_run": 1}}})
    assert pf.is_complete(tmp_path / "r.json") is False
    _write(tmp_path / "r.json", {"planner_runs": [{"status": "ok"}], "codegen_runs": [{"status": "failed"}],
                                 "summary": {"codegen_status": {"not_run": 0}}})
    assert pf.is_complete(tmp_path / "r.json") is True


def test_nfr_ac70_recheck_reports_every_changed_score():
    old = {"planner_runs": [{"dataset": "a", "status": "ok", "outcome_all": {"fix_rate": 1.0}, "seconds": 1}],
           "codegen_runs": [{"dataset": "a", "status": "ok", "outcome": {"fix_rate": 0.5}}]}
    new = json.loads(json.dumps(old))
    new["planner_runs"][0]["seconds"] = 9
    assert pf.compare_scores(old, new) == {"complete": True, "compared": 2, "differences": []}
    new["codegen_runs"][0]["outcome"]["fix_rate"] = 0.25
    got = pf.compare_scores(old, new)
    assert got["complete"] is False
    assert [d["run"] for d in got["differences"]] == ["codegen_runs a"]
    new["codegen_runs"] = []
    assert pf.compare_scores(old, new)["complete"] is False


def test_nfr_ac70_tool_environment_stays_in_the_project_and_out_of_git():
    ignored = (pf.REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert pf.TOOLS_DIR.parent == pf.REPO and f"/{pf.TOOLS_DIR.name}/" in ignored
    names = [s.name for s in pf.build_steps()]
    assert names.index("rq3-names-llama") < names.index("autoclean") < names.index("flash")


def _tool_setup(monkeypatch, tmp_path, version, fails=None):
    """run_tool with recorded commands; the command that contains `fails` ends with exit code 1."""
    calls = []

    def fake(command, env=None):
        calls.append((command, env or {}))
        folder = tmp_path / "tools" / "learn2clean-py311"
        folder.mkdir(parents=True, exist_ok=True)
        bad = fails is not None and fails in command
        return (1, f"{Path.home()}/x: No matching distribution found for torch") if bad else (0, "")

    monkeypatch.setattr(pf, "TOOLS_DIR", tmp_path / "tools")
    monkeypatch.setattr(pf, "RESULTS", tmp_path)
    monkeypatch.setattr(pf, "PYTHON_VERSION", version)
    monkeypatch.setattr(pf, "logged", fake)
    return calls


def test_nfr_ac70_failed_tool_setup_starts_no_run(monkeypatch, tmp_path):
    calls = _tool_setup(monkeypatch, tmp_path, (3, 11), fails="-r")
    assert pf.run_tool("learn2clean") == 1
    assert len(calls) == 2 and not any("eval.external" in c for c, _ in calls)
    note = (tmp_path / "setup-failed-learn2clean.txt").read_text(encoding="utf-8")
    assert "requirements-learn2clean.txt" in note and "No matching distribution found for torch" in note
    assert str(Path.home()) not in note
    _tool_setup(monkeypatch, tmp_path, (3, 11))
    assert pf.run_tool("learn2clean") == 0
    assert not (tmp_path / "setup-failed-learn2clean.txt").exists()


def test_nfr_ac70_learn2clean_is_installed_from_the_pinned_commit(monkeypatch, tmp_path):
    calls = _tool_setup(monkeypatch, tmp_path, (3, 11))
    assert pf.run_tool("learn2clean") == 0
    commands = [c for c, _ in calls]
    assert commands[0] == [sys.executable, "-m", "venv", str(tmp_path / "tools" / "learn2clean-py311")]
    assert commands[2][-2:] == ["--no-deps", pf.LEARN2CLEAN]
    assert pf.LEARN2CLEAN.endswith("@d188fcb990f246b39b2fba3eea8ab6528b14e2f1")
    assert commands[-1][2:5] == ["eval.external", "--tool", "learn2clean"]
    names = [s.name for s in pf.build_steps()]
    assert names.index("autoclean-auto") < names.index("learn2clean") < names.index("flash")


def test_nfr_ac70_learn2clean_gets_python_311_inside_the_project(monkeypatch, tmp_path):
    calls = _tool_setup(monkeypatch, tmp_path, (3, 13))
    assert pf.run_tool("learn2clean") == 0
    command, env = next((c, e) for c, e in calls if "--python" in c and "venv" in c)
    assert command[command.index("--python") + 1] == "3.11"
    tools = str(tmp_path / "tools")
    assert command[-1] == str(tmp_path / "tools" / "learn2clean-py311")
    assert all(env[k].startswith(tools) for k in ("UV_PYTHON_INSTALL_DIR", "UV_CACHE_DIR"))
    assert env["UV_PYTHON_INSTALL_BIN"] == env["UV_PYTHON_INSTALL_REGISTRY"] == "0"
    assert not any(c[:3] == [sys.executable, "-m", "venv"] and c[3].endswith("py311") for c, _ in calls)


def test_nfr_ac70_autoclean_keeps_its_environment(monkeypatch, tmp_path):
    calls = _tool_setup(monkeypatch, tmp_path, (3, 13))
    (tmp_path / "tools" / "autoclean").mkdir(parents=True)
    assert pf.run_tool("autoclean") == 0
    assert calls[0][0] == [sys.executable, "-m", "venv", str(tmp_path / "tools" / "autoclean")]


def test_nfr_ac70_logged_shows_and_keeps_the_last_lines(capfd):
    script = "import sys; print('a'); print('b', file=sys.stderr); sys.exit(3)"
    code, tail = pf.logged([sys.executable, "-c", script])
    assert code == 3 and {"a", "b"} <= set(tail.split())
    assert "b" in capfd.readouterr().out


def test_nfr_ac70_rechecks_the_neutral_name_reports_too(monkeypatch, tmp_path):
    steps = {s.name: s for s in pf.build_steps()}
    names = {n: s.result.name for n, s in steps.items() if n.startswith("recheck")}
    assert set(names) == {"recheck-qwen", "recheck-llama", "recheck-qwen-names", "recheck-llama-names"}
    step = steps["recheck-qwen-names"]
    stem = f"codegen-{pf.provider.slug(pf.QWEN)}-neutral_names.json"
    assert step.result.name == f"recheck-{stem}" and [p.name for p in step.needs] == [stem]
    report = {"planner_runs": [], "codegen_runs": [{"dataset": "a", "status": "ok", "outcome": {}}]}
    seen = []

    class Done:
        returncode = 0

    monkeypatch.setattr(pf, "RESULTS", tmp_path / "stored")
    monkeypatch.setattr(pf, "FRESH", tmp_path / "fresh")
    _write(tmp_path / "stored" / stem, report)
    _write(tmp_path / "fresh" / stem, report)
    monkeypatch.setattr(pf.subprocess, "run", lambda command, **kw: seen.append(command) or Done())
    assert pf.recheck(pf.QWEN, "neutral_names") == 0
    assert seen[0][seen[0].index("--ablation") + 1] == "neutral_names" and "--replay-only" in seen[0]
    assert pf.is_complete(tmp_path / "stored" / f"recheck-{stem}")


def test_nfr_ac82_code_check_steps_come_before_the_daily_step():
    steps = {s.name: s for s in pf.build_steps()}
    order = list(steps)
    for name in ("code-check-qwen", "code-check-llama"):
        assert order.index(name) < order.index("flash")
        assert steps[name].command[-1] == "--output-check" and steps[name].model
        assert steps[name].result.name.startswith("codegen-")
        assert steps[name].result.name.endswith("-output_check.json")
