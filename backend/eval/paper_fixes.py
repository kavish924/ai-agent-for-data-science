"""Run every open evaluation step of the paper in one resumable go (Spec 10 AC-70).

    python -m eval.paper_fixes            # all open steps, in order
    python -m eval.paper_fixes --list     # show what is done and what is open
    python -m eval.paper_fixes --only rq2-names

Start it again after a stop: finished steps are skipped and every model answer is cached. After each step
the new answers and results are committed and pushed, nothing else.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config import settings

from . import documented, external, harness, provider

RESULTS = harness.EVAL_DIR / "results"
LABELS = harness.EVAL_DIR / "benchmark" / "annotation"
BACKEND = harness.EVAL_DIR.parent
REPO = BACKEND.parent
FRESH = harness.EVAL_DIR / "benchmark" / "build" / "fresh-results"  # gitignored
TOOLS_DIR = REPO / ".eval-tools"  # gitignored; the outside tools' own Python environments
SAVED = ("backend/eval/cache", "backend/eval/results", "backend/eval/benchmark/annotation/natural-*",
         "backend/eval/benchmark/annotation/sheet-blank.csv")  # never an annotator's own sheet
QWEN = "qwen2.5:14b-instruct-q4_K_M"
LLAMA = "llama3.1:8b-instruct-q4_K_M"
FLASH_LITE = "gemini-3.5-flash-lite"
TOOL_ENV = {"autoclean": "autoclean", "autoclean_auto": "autoclean",  # tool -> its environment
            "learn2clean": "learn2clean"}
PYTHON_VERSION = sys.version_info[:2]
UV = "uv==0.14.0"
LEARN2CLEAN = "git+https://github.com/LaureBerti/Learn2Clean@d188fcb990f246b39b2fba3eea8ab6528b14e2f1"


@dataclass(frozen=True)
class Step:
    name: str
    title: str
    command: list[str]  # arguments of this Python, or of `python` when given
    result: Path | None = None
    model: str | None = None  # Ollama model it needs
    fresh: Path | None = None  # written here first, kept only when it covers more
    needs: tuple[Path, ...] = ()  # results that must be complete first
    env: dict[str, str] = field(default_factory=dict)  # settings for this step only
    essential: bool = False  # setup: when it fails, nothing after it starts


def _local(module: str, model: str, *more: str) -> list[str]:
    return ["-m", f"eval.{module}", "--live", "--provider", "ollama", "--model", model,
            "--cache", "eval/cache", *more]


def build_steps() -> list[Step]:
    q, m = provider.slug(QWEN), provider.slug(LLAMA)
    names, checked = "neutral_names", "neutral_names_checked"
    pools = tuple(LABELS / f"natural-plans-{m}.json" for m in ("flash-lite", "qwen", "llama"))
    steps = [
        Step("fetch", "download the public tables", ["-m", "eval.fetch_datasets"], essential=True),
        Step("build", "build the 57 test tables",
             ["-m", "eval.build_benchmark", "--samples", "--manifest", "--seeds", "1", "2", "3"],
             essential=True),
        Step("replay", "check the setup: repeat a saved run from its stored answers",
             _local("plan_quality", QWEN, "--ablation", names, "--replay-only", "--out", str(FRESH)),
             essential=True),
        Step("llama-check", "RQ1 copy check, Llama", _local("plan_quality", LLAMA, "--ablation", checked),
             RESULTS / f"plan-quality-{m}-{checked}.json", LLAMA),
        *(Step(f"natural-{short}", f"plans for the uncorrupted tables, {short.title()} (for the label sheet)",
               _local("plan_quality", model, "--golden", str(LABELS / "golden-unlabelled.json"),
                      "--data-dir", "eval/benchmark/data", "--out", str(LABELS),
                      "--stem", f"natural-plans-{short}"),
               LABELS / f"natural-plans-{short}.json", model)
          for short, model in (("qwen", QWEN), ("llama", LLAMA))),
        Step("label-sheet", "blank label sheet with the steps of all planners",
             ["-m", "eval.annotate", "make", "--pool", *map(str, pools)], needs=pools),
        Step("rq2-names", "RQ2 neutral names, Qwen", _local("downstream", QWEN, "--ablation", names),
             RESULTS / f"downstream-live-{q}-{names}.json", QWEN),
        Step("rq2-checked", "RQ2 neutral names with the copy check, Qwen",
             _local("downstream", QWEN, "--ablation", checked),
             RESULTS / f"downstream-live-{q}-{checked}.json", QWEN),
        Step("rq3-names-qwen", "RQ3 neutral names, Qwen", _local("codegen", QWEN, "--ablation", names),
             RESULTS / f"codegen-{q}-{names}.json", QWEN),
        Step("rq3-names-llama", "RQ3 neutral names, Llama", _local("codegen", LLAMA, "--ablation", names),
             RESULTS / f"codegen-{m}-{names}.json", LLAMA),
        *(Step(f"recheck-{short}", f"check that {short.title()}'s stored RQ3 scores did not change",
               ["-m", "eval.paper_fixes", "--recheck", model],
               RESULTS / f"recheck-codegen-{provider.slug(model)}.json")
          for short, model in (("qwen", QWEN), ("llama", LLAMA))),
        *(Step(f"recheck-{short}-names", f"the same for {short.title()} with neutral names",
               ["-m", "eval.paper_fixes", "--recheck", model, names],
               RESULTS / f"recheck-codegen-{provider.slug(model)}-{names}.json",
               needs=(RESULTS / f"codegen-{provider.slug(model)}-{names}.json",))
          for short, model in (("qwen", QWEN), ("llama", LLAMA))),
        *(Step(tool.replace("_", "-"), f"outside tool {tool}", ["-m", "eval.paper_fixes", "--tool", tool],
               RESULTS / f"external-{tool}.json")
          for tool in TOOL_ENV),
        *(Step(f"documented-{short}", f"documented problems in real tables, {short.title()}",
               _local("documented", model, "--runs", "3"),
               RESULTS / f"documented-{provider.slug(model)}.json", model)
          for short, model in (("qwen", QWEN), ("llama", LLAMA))),
        Step("documented-flash-lite", "documented problems in real tables, Gemini 3.5 Flash-Lite",
             ["-m", "eval.documented", "--live", "--cache", "eval/cache", "--runs", "3"],
             RESULTS / f"documented-{FLASH_LITE}.json", env={"GEMINI_MODEL": FLASH_LITE}),
        *(Step(f"asked-neutral-{short}", f"real tables, asked with neutral names, {title}",
               [*command, "--variant", documented.LATER],
               RESULTS / f"documented-{provider.slug(model)}-{documented.LATER}.json", local, env=env)
          for short, title, model, local, env, command in (
              ("flash-lite", "Gemini 3.5 Flash-Lite", FLASH_LITE, None, {"GEMINI_MODEL": FLASH_LITE},
               ["-m", "eval.documented", "--live", "--cache", "eval/cache", "--runs", "3"]),
              ("qwen", "Qwen", QWEN, QWEN, {}, _local("documented", QWEN, "--runs", "3")),
              ("llama", "Llama", LLAMA, LLAMA, {}, _local("documented", LLAMA, "--runs", "3")))),
        *(Step(f"code-check-{short}", f"RQ3 code with an output check and new attempts, {short.title()}",
               _local("codegen", model, "--output-check"),
               RESULTS / f"codegen-{provider.slug(model)}-output_check.json", model)
          for short, model in (("qwen", QWEN), ("llama", LLAMA))),
        # Last and once a day: the free quota ends it. The model is set here because .env may name another.
        Step("flash", "RQ1 Gemini 3.5 Flash, today's free quota",
             ["-m", "eval.plan_quality", "--live", "--cache", "eval/cache", "--runs", "3",
              "--min-interval", "13", "--stem", "plan-quality-flash", "--out", str(FRESH)],
             RESULTS / "plan-quality-flash.json", fresh=FRESH / "plan-quality-flash.json",
             env={"GEMINI_MODEL": "gemini-3.5-flash"}),
    ]
    return steps


def is_complete(path: Path) -> bool:
    """Every run got an answer from the provider. A model's own failure is a result, not a gap."""
    if not path.exists():
        return False
    report = json.loads(path.read_text(encoding="utf-8"))
    if "complete" in report:
        return bool(report["complete"])

    def silent(node: Any) -> bool:
        if isinstance(node, dict):
            return node.get("status") == "not_run" or any(silent(v) for v in node.values())
        return isinstance(node, list) and any(silent(v) for v in node)

    return not silent(report)


def compare_scores(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Stored RQ3 runs against the same answers scored again (AC-66)."""
    def scores(report: dict[str, Any]) -> dict[str, Any]:
        return {f"{part} {r['dataset']}": {k: r.get(k) for k in ("status", "outcome", "outcome_all",
                                                                 "outcome_reviewed")}
                for part in ("planner_runs", "codegen_runs") for r in report[part]}

    a, b = scores(old), scores(new)
    changed = [{"run": k, "stored": a.get(k), "now": b.get(k)} for k in sorted(set(a) | set(b))
               if a.get(k) != b.get(k)]
    return {"complete": not changed, "compared": len(a), "differences": changed}


def recheck(model: str, ablation: str | None = None) -> int:
    """Score the stored answers again, with no model, and compare with the stored result."""
    name = f"codegen-{provider.slug(model)}{f'-{ablation}' if ablation else ''}.json"
    more = ["--ablation", ablation] if ablation else []
    code = subprocess.run([sys.executable, *_local("codegen", model, "--replay-only", "--out", str(FRESH),
                                                   *more)], cwd=BACKEND).returncode
    if code or not (FRESH / name).exists():
        return code or 1
    old, new = (json.loads((d / name).read_text(encoding="utf-8")) for d in (RESULTS, FRESH))
    result = compare_scores(old, new)
    (RESULTS / f"recheck-{name}").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(f"{result['compared']} runs compared, {len(result['differences'])} differ")
    return 0 if result["complete"] else 1


def logged(command: list[str], env: dict[str, str] | None = None) -> tuple[int, str]:
    """Run a command, show its output live, and return its exit code and last lines."""
    tail: deque[str] = deque(maxlen=40)
    with subprocess.Popen(command, cwd=BACKEND, env={**os.environ, "PYTHONUNBUFFERED": "1", **(env or {})},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace") as proc:
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="", flush=True)
            tail.append(line)
    return proc.returncode, "".join(tail)


def _python(folder: Path) -> Path:
    return folder / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def _environment(env: str, folder: Path) -> list[tuple[list[str], dict[str, str]]]:
    """Commands that create the tool's Python environment. Learn2Clean's pinned packages need Python 3.11.

    uv takes an installed 3.11 or downloads one. The settings keep the download and the cache in TOOLS_DIR
    and leave PATH and the Windows registry alone.
    """
    if env != "learn2clean" or PYTHON_VERSION == (3, 11):
        return [([sys.executable, "-m", "venv", str(folder)], {})]
    uv = TOOLS_DIR / "uv"
    inside = {"UV_PYTHON_INSTALL_DIR": str(TOOLS_DIR / "python"), "UV_CACHE_DIR": str(TOOLS_DIR / "uv-cache"),
              "UV_PYTHON_INSTALL_BIN": "0", "UV_PYTHON_INSTALL_REGISTRY": "0", "UV_NO_CONFIG": "1"}
    return [([sys.executable, "-m", "venv", str(uv)], {}),
            ([str(_python(uv)), "-m", "pip", "install", UV], {}),
            ([str(_python(uv)), "-m", "uv", "venv", "--no-project", "--clear", "--seed",
              "--python", "3.11", str(folder)], inside)]


def run_tool(tool: str) -> int:
    """Set up the tool's own environment once, inside the project folder, then score the tool."""
    env = TOOL_ENV[tool]
    folder = TOOLS_DIR / ("learn2clean-py311" if env == "learn2clean" else env)
    python = _python(folder)
    ready_mark = folder / "ready.txt"
    commands: list[tuple[list[str], dict[str, str]]] = []
    if not ready_mark.exists():
        needs = harness.EVAL_DIR / "external_tools" / f"requirements-{env}.txt"
        commands = [*_environment(env, folder), ([str(python), "-m", "pip", "install", "-r", str(needs)], {})]
        if env == "learn2clean":  # --no-deps: it also asks for packages the cleaning never loads
            commands.append(([str(python), "-m", "pip", "install", "--no-deps", LEARN2CLEAN], {}))
    failure = RESULTS / f"setup-failed-{env}.txt"
    for command, extra in commands:
        code, tail = logged(command, extra)
        if code:  # saved with the results, so the cause can be read later
            note = f"exit code {code}: {' '.join(command)}\n\n{tail}"
            failure.write_text(external.without_home(note), encoding="utf-8")
            print(f"    setup of {env} failed; the last lines are in {failure.name}", flush=True)
            return code
    if commands:
        ready_mark.write_text("installed\n", encoding="utf-8")
    failure.unlink(missing_ok=True)
    return logged([sys.executable, "-m", "eval.external", "--tool", tool, "--python", str(python)])[0]


def _scored(path: Path) -> int:
    if not path.exists():
        return -1
    report = json.loads(path.read_text(encoding="utf-8"))
    return int(report["summary"]["planners"].get("llm", {}).get("scored") or 0)


def keep_better(new: Path, stored: Path) -> None:
    if _scored(new) > _scored(stored):
        for suffix in (".json", ".md"):
            shutil.copyfile(new.with_suffix(suffix), stored.with_suffix(suffix))


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def check_branch(repo: Path) -> None:
    branch = _git(repo, "branch", "--show-current").stdout.strip()
    if branch in ("", "main", "master"):
        raise SystemExit(f"This never runs on '{branch or 'no branch'}' (not on main). "
                         "Run: git checkout m9c-referee-fixes")


def save_results(message: str, repo: Path = REPO) -> str:
    """Commit and push answers and results, leaving every other change alone."""
    paths = [p for p in SAVED if any(repo.glob(p))]
    _git(repo, "add", "--", *paths)
    if _git(repo, "diff", "--cached", "--quiet", "--", *paths).returncode == 0:
        return "nothing new"
    made = _git(repo, "commit", "-m", message, "--", *paths)
    if made.returncode:
        return "commit failed: " + (made.stderr or made.stdout).strip()[-300:]
    for _ in range(2):
        if _git(repo, "push").returncode == 0:
            return "pushed"
        pulled = _git(repo, "pull", "--rebase", "--autostash")
        if pulled.returncode:
            _git(repo, "rebase", "--abort")
            return "saved here, not pushed: " + (pulled.stderr or pulled.stdout).strip()[-300:]
    return "saved here, not pushed (no connection?)"


def gemini_configured() -> bool:
    return settings.gemini_configured


def ready(step: Step) -> str | None:
    """Why the step cannot start now, or None."""
    waiting = [p.name for p in step.needs if not is_complete(p)]
    if waiting:
        return "waits for " + ", ".join(waiting)
    if step.name.startswith(("documented-", "asked-neutral-")) and not documented.is_checked():
        return "nobody has checked the table list yet (eval/benchmark/documented.json)"
    if "GEMINI_MODEL" in step.env and not gemini_configured():
        return "no Gemini key in .env"
    if step.model is None:
        return None
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=10) as answer:
            installed = {m["name"] for m in json.load(answer)["models"]}
    except (OSError, ValueError, KeyError):
        return "Ollama does not answer; start it from the Start menu"
    return None if step.model in installed else f"model missing; run: ollama pull {step.model}"


def execute(step: Step) -> int:
    code = subprocess.run([sys.executable, *step.command], cwd=BACKEND,
                          env={**os.environ, **step.env}).returncode
    if step.fresh and step.result and step.fresh.exists():
        keep_better(step.fresh, step.result)
    return code


def run_all(steps: list[Step], *, runner: Callable[[Step], int], save: Callable[[Step], Any],
            ready: Callable[[Step], str | None]) -> dict[str, str]:
    outcome: dict[str, str] = {}
    broken = ""
    for i, step in enumerate(steps, 1):
        if step.result and is_complete(step.result):
            outcome[step.name] = "already done"
            continue
        if broken:
            outcome[step.name] = f"not started: {broken} must work first"
            continue
        reason = ready(step)
        if reason:
            outcome[step.name] = f"skipped: {reason}"
            print(f"\n=== {i}/{len(steps)} {step.title}: {outcome[step.name]}", flush=True)
            continue
        print(f"\n=== {i}/{len(steps)} {step.title} (started {time.strftime('%H:%M')})", flush=True)
        started = time.monotonic()
        code = runner(step)
        if step.result:
            done = is_complete(step.result)
            state = ("done" if done else "incomplete" if step.result.exists()
                     else f"failed (exit code {code})")
        else:
            state = "done" if code == 0 else f"failed (exit code {code})"
        outcome[step.name] = state
        if step.essential and state != "done":
            broken = step.name
        print(f"=== {step.title}: {state} after {(time.monotonic() - started) / 60:.0f} min", flush=True)
        save(step)
    return outcome


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="show the steps and stop")
    parser.add_argument("--only", nargs="+", help="step names")
    parser.add_argument("--recheck", nargs="+", metavar="MODEL", help=argparse.SUPPRESS)  # used by the steps
    parser.add_argument("--tool", choices=list(TOOL_ENV), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.recheck:
        return recheck(*args.recheck)
    if args.tool:
        return run_tool(args.tool)
    steps = [s for s in build_steps() if not args.only or s.name in args.only]
    if not steps:
        print("no such step; see --list")
        return 2
    if args.list:
        for s in steps:
            print(f"{s.name:18} {'done' if s.result and is_complete(s.result) else 'open':5} {s.title}")
        return 0
    check_branch(REPO)

    def save(step: Step) -> None:
        print(f"    results: {save_results(f'Eval: {step.title}')}", flush=True)

    outcome = run_all(steps, runner=execute, save=save, ready=ready)
    print("\nSummary")
    for name, state in outcome.items():
        print(f"  {name:18} {state}")
    left = [n for n, s in outcome.items() if s not in ("done", "already done")]
    print("\nEverything is finished." if not left
          else "\nStart the script again later to finish: " + ", ".join(left))
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
