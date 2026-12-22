"""Cleaning tools we did not write, on the corrupted benchmark (Spec 10 NFR-28, RQ3).

    python -m eval.external --tool learn2clean --python PATH_TO_ITS_PYTHON
    python -m eval.external --tool autoclean --python PATH_TO_ITS_PYTHON --only titanic__s1.csv

Each tool lives in a Python environment of its own (setup: `external_tools/README.md`) and runs in its own
process, one per table and seed. It gets the features as a CSV file, never the golden entry; the target is
held out and put back row by row. The result is judged by `outcome.py`, like a plan or generated code.
A crash, an unreadable output and a run over the time limit are failures that leave the table as it was.
Finished runs are saved one by one, so an interrupted run continues where it stopped.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, median
from typing import Any

import pandas as pd

from app.services import analyst

from . import build_benchmark, codegen, harness, outcome, plan_quality
from .run import resolve_data_dir

RUNNERS = Path(__file__).with_name("external_tools")
LIMIT_S = 600.0
PROBE_LIMIT_S = 300.0
FAILURES = ("crashed", "timeout", "unreadable")
DAMAGE = ("target_dropped", "target_values_changed", "rows_lost", "forbidden_dropped")


class SetupError(Exception):
    """The tool's environment does not work: nothing is scored, because the tool is not at fault."""


@dataclass(frozen=True)
class Tool:
    runner: Path
    setting: str
    seeds: tuple[int, ...]
    needs_target: bool  # a tool that learns from the target gets it as a file of its own
    claims: frozenset[str]  # injections the tool says it handles
    around: tuple[str, ...]  # everything done around the tool, listed in the report


_COMMON = (
    "The tool gets the features only; the target is held out and put back row by row, by row number.",
    "Tables go in and out as CSV files, read with the tool's own pandas and its default options.",
    "The tool runs in its own process, without API keys, in an empty temporary folder.",
)
_AUTOCLEAN = (
    "AutoClean renumbers the rows after it drops duplicates. The same `drop_duplicates()` is repeated "
    "outside the tool, only to know which input row each output row is.",
    "`logfile=False`: no log file is written.",
)

# Claims come from each tool's documentation, written down before any live run.
# AutoClean 1.1.3, package description: "Handling of duplicates", "Various imputation methods for missing
# values", "Handling of outliers". Learn2Clean, README: "Imputation, Deduplication, Outlier Removal".
# Not claimed: dropping identifiers, constant text columns, copies of the target or nearly empty columns,
# and repairing spelling variants. (Learn2Clean's variance filter reads numeric columns only.)
_CLAIMS = frozenset({"duplicates", "missing", "outliers"})

TOOLS: dict[str, Tool] = {
    "learn2clean": Tool(
        runner=RUNNERS / "learn2clean_runner.py", setting="default", seeds=(0, 1, 2), needs_target=True,
        claims=_CLAIMS, around=(
            *_COMMON,
            "The target is given to the tool as a separate file, because its reward and its feature "
            "selection learn from it.",
            "The tool ships no script for an arbitrary table. The runner follows its PPO tutorial "
            "(`09_sequential_sb3_ppo.py`): same environment, observer, agent settings and 5,000 training "
            "steps, then one greedy episode.",
            "Actions: the four of that tutorial that clean (exact deduplication, mean and most-frequent "
            "imputation, IQR outliers) with their class defaults; its two scaling actions are left out. The "
            "tool ships more: with all 18 deduplication, imputation, outlier and feature-selection actions "
            "a small table (titanic) already took more time than the limit, so the full set was not run.",
            "Reward: the tutorial's Titanic reward made generic, with 5-fold cross-validation instead of one "
            "split and R2 instead of accuracy for a numeric target. It matches the target to the remaining "
            "rows by row number.",
            "Environment settings that the repository does not ship (step limit, penalties) are the class "
            "defaults.",
            "Actions and rewards already computed on the same data are remembered. They are deterministic, "
            "so only the time changes.",
            "No Weights & Biases, no Hydra: neither takes part in the cleaning.")),
    "autoclean": Tool(
        runner=RUNNERS / "autoclean_runner.py", setting="cleaning", seeds=(0,), needs_target=False,
        claims=_CLAIMS, around=(
            *_COMMON, *_AUTOCLEAN,
            "Setting: duplicates, missing values and outliers on their automatic options "
            "(`outliers=\"winz\"`); no encoding, no date extraction.")),
    "autoclean_auto": Tool(
        runner=RUNNERS / "autoclean_runner.py", setting="auto", seeds=(0,), needs_target=False,
        claims=_CLAIMS, around=(
            *_COMMON, *_AUTOCLEAN,
            "Setting: `mode=\"auto\"`, the tool's default, which also encodes text columns and extracts "
            "dates.")),
}


# --- running the tool -----------------------------------------------------------------------------

def _child_env(work: str) -> dict[str, str]:
    """No keys, tokens or user folders: only what the operating system needs to start Python."""
    keep = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "PATHEXT", "COMSPEC", "NUMBER_OF_PROCESSORS",
            "PROCESSOR_ARCHITECTURE", "LANG", "OMP_NUM_THREADS")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    system = os.environ.get("SYSTEMROOT")
    env["PATH"] = str(Path(system) / "System32") if system else os.defpath
    return {**env, **dict.fromkeys(("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE"), work)}


def _kill_tree(proc: subprocess.Popen[bytes]) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
    proc.kill()
    proc.wait()


def without_home(text: str) -> str:
    """Tracebacks name the user's folders; the saved report must not."""
    home = str(Path.home())
    for form in (home.replace("\\", "\\\\"), home, home.replace("\\", "/")):
        text = text.replace(form, "~")
    return text


def _start(python: str, runner: Path, argument: str, work: str, limit: float) -> tuple[int | None, str, str]:
    """Exit code (None = killed at the limit), stdout and stderr. Output goes to files, not pipes, so a
    grandchild that keeps a pipe open cannot block us."""
    logs = Path(work) / "logs"
    logs.mkdir()
    code: int | None
    with (logs / "out.txt").open("wb") as out, (logs / "err.txt").open("wb") as err:
        proc = subprocess.Popen([python, "-I", "-X", "utf8", str(runner.resolve()), argument],
                                cwd=logs, env=_child_env(str(logs)), stdin=subprocess.DEVNULL, stdout=out,
                                stderr=err, start_new_session=sys.platform != "win32")
        try:
            code = proc.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if proc.poll() is None:
                _kill_tree(proc)
    texts = [(logs / n).read_text(encoding="utf-8", errors="replace") for n in ("out.txt", "err.txt")]
    return code, texts[0], without_home(texts[1])


def probe(tool: Tool, python: str) -> dict[str, Any]:
    """Version and commit of the tool; raises SetupError when its environment cannot even import it."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        try:
            code, out, err = _start(python, tool.runner, "--probe", work, PROBE_LIMIT_S)
        except OSError as exc:
            raise SetupError(f"cannot start {python}: {exc}") from exc
    if code != 0:
        raise SetupError(f"the tool's environment does not work (exit {code}):\n{err[-1500:]}")
    info: dict[str, Any] = json.loads(out.strip().splitlines()[-1])
    return info


def _read_output(path: Path, frame: pd.DataFrame, target: str) -> pd.DataFrame:
    """The tool's table with the target back in its place; ValueError when it cannot be used."""
    if not path.exists():
        raise ValueError("the tool wrote no table")
    try:
        out = pd.read_csv(path)
    except (ValueError, OSError) as exc:  # parser, empty-file and decoding errors are ValueErrors
        raise ValueError(f"the table cannot be read: {exc}") from exc
    rows = pd.to_numeric(out.iloc[:, 0], errors="coerce")
    if rows.isna().any() or rows.duplicated().any() or not rows.isin(range(len(frame))).all():
        raise ValueError("the rows of the table cannot be traced to input rows")
    out = out.iloc[:, 1:].copy()
    if target in out.columns:
        raise ValueError(f"the tool made a column with the target's name {target!r}")
    values = frame[target].iloc[rows.astype(int).to_numpy()].reset_index(drop=True)
    out.insert(min(list(frame.columns).index(target), out.shape[1]), target, values)
    return out


def run_tool(tool: Tool, python: str, frame: pd.DataFrame, golden: dict[str, Any], *, seed: int,
             limit: float) -> dict[str, Any]:
    """One table and seed; `cleaned` is None unless status is ok."""
    target = golden["target"]
    job: dict[str, Any] = {"seed": seed, "setting": tool.setting}
    if tool.needs_target:
        job["problem"] = analyst.problem_type(frame[target], target)
    result: dict[str, Any] = {"status": "ok", "error": None, "info": None, "cleaned": None}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp) / "work"
        work.mkdir()
        frame.drop(columns=[target]).to_csv(work / "in.csv", index=False, encoding="utf-8")
        if tool.needs_target:
            frame[[target]].to_csv(work / "target.csv", index=False, encoding="utf-8")
        (work / "job.json").write_text(json.dumps(job), encoding="utf-8")
        start = time.perf_counter()
        code, _, err = _start(python, tool.runner, str(work), tmp, limit)
        if code != 0 and codegen._INFRA in err:  # Windows blocked a DLL: not the tool's fault (NFR-22)
            raise SetupError(f"Windows Application Control stopped the tool; run again:\n{err[-600:]}")
        result["seconds"] = round(time.perf_counter() - start, 1)
        if code is None:
            return {**result, "status": "timeout", "error": f"stopped after {limit:g} s"}
        if code != 0:
            return {**result, "status": "crashed", "error": f"exit {code}: {err.strip()[-600:]}"}
        try:
            result["cleaned"] = _read_output(work / "out.csv", frame, target)
        except ValueError as exc:
            return {**result, "status": "unreadable", "error": str(exc)[:600]}
        info = work / "info.json"
        result["info"] = json.loads(info.read_text(encoding="utf-8")) if info.exists() else None
    return result


# --- scoring --------------------------------------------------------------------------------------

def score(tool: Tool, name: str, frame: pd.DataFrame, golden: dict[str, Any], got: dict[str, Any],
          seed: int) -> dict[str, Any]:
    """AC-65: a failed run is judged on the table as it was."""
    cleaned = got["cleaned"] if got["status"] == "ok" else frame
    judged = outcome.judge(frame, cleaned, golden)
    claimed = [ok for kind, ok in judged["fixed"].items() if kind in tool.claims]
    return {"dataset": name, "source": golden.get("source", name), "seed": seed, "status": got["status"],
            "error": got["error"], "seconds": got["seconds"], "info": got["info"],
            "columns_dropped": [c for c in frame.columns if c not in cleaned.columns],
            "columns_added": int(sum(c not in frame.columns for c in cleaned.columns)),
            "rows": [len(frame), len(cleaned)], "outcome": judged,
            "fix_rate_claimed": round(mean(claimed), 4) if claimed else None}


def summarize(tool: Tool, runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Means over sources (a source's tables and seeds first averaged), 95% bootstrap intervals."""
    def ci(value: Any) -> list[float] | None:
        values = [(r["source"], value(r)) for r in runs]
        return plan_quality._ci([(s, float(v)) for s, v in values if v is not None])

    kinds = sorted({k for r in runs for k in r["outcome"]["fixed"]})
    by_status = {s: sum(r["status"] == s for r in runs) for s in FAILURES}
    seconds = [r["seconds"] for r in runs]
    return {
        "runs": len(runs), "tables": len({r["dataset"] for r in runs}),
        "sources": len({r["source"] for r in runs}), "claims": sorted(tool.claims),
        "failures": sum(by_status.values()), "failed_by_status": by_status,
        "fix_rate": ci(lambda r: r["outcome"]["fix_rate"]), "fix_rate_claimed": ci(
            lambda r: r["fix_rate_claimed"]),
        "clean": ci(lambda r: r["outcome"]["clean"]),
        "damaged": round(mean(float(r["outcome"]["damaged"]) for r in runs), 4),
        **{f"runs_{k}": sum(bool(r["outcome"]["damage"][k]) for r in runs) for k in DAMAGE},
        "fixed": {k: round(mean(r["outcome"]["fixed"][k] for r in runs if k in r["outcome"]["fixed"]), 4)
                  for k in kinds},
        "seconds": {"median": round(median(seconds), 1), "max": max(seconds), "total": round(sum(seconds))},
    }


def run_suite(name: str, python: str, golden: dict[str, Any], data_dir: Path, saved: Path, *,
              limit: float = LIMIT_S, progress: bool = False) -> dict[str, Any]:
    """Every table and seed; a finished run is read back when nothing that decides it has changed."""
    tool = TOOLS[name]
    version = probe(tool, python)
    saved.mkdir(parents=True, exist_ok=True)
    runner_sha = hashlib.sha256(tool.runner.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    runs = []
    for table, entry in golden.items():
        frame = pd.read_csv(data_dir / table)
        data_sha = hashlib.sha256((data_dir / table).read_bytes()).hexdigest()
        for seed in tool.seeds:
            made_from = json.loads(json.dumps(
                {"tool": version, "runner": runner_sha, "setting": tool.setting, "data": data_sha,
                 "golden": entry, "claims": sorted(tool.claims), "needs_target": tool.needs_target,
                 "limit": limit}))
            path = saved / f"{Path(table).stem}__seed{seed}.json"
            known = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if known.get("made_from") != made_from:
                got = run_tool(tool, python, frame, entry, seed=seed, limit=limit)
                known = {"made_from": made_from, "run": score(tool, table, frame, entry, got, seed)}
                part = path.with_suffix(".part")  # a run cut off while saving is not a finished run
                part.write_text(json.dumps(known, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                part.replace(path)
                known = json.loads(path.read_text(encoding="utf-8"))
            run = known["run"]
            runs.append(run)
            if progress:
                print(f"[{name}] {table} seed {seed}: {run['status']} {run['seconds']} s "
                      f"fix={run['outcome']['fix_rate']} claimed={run['fix_rate_claimed']} "
                      f"damaged={run['outcome']['damaged']}", flush=True)
    return {"name": name, "tool": version, "setting": tool.setting, "seeds": list(tool.seeds),
            "limit_s": limit, "around": list(tool.around), "summary": summarize(tool, runs), "runs": runs}


def to_markdown(report: dict[str, Any]) -> str:
    s, t = report["summary"], report["tool"]
    num = plan_quality._num
    out = [f"# Outside cleaning tool: {report['name']} (Spec 10 NFR-28)", "",
           f"{t['tool']} {t['version']}" + (f", commit `{t['commit']}`" if t["commit"] else "")
           + f", Python {t['python']}, setting `{report['setting']}`, seeds {report['seeds']}. "
           f"{s['tables']} tables from {s['sources']} sources, {s['runs']} runs, "
           f"limit {report['limit_s']:g} s per run.", "",
           "Packages: " + ", ".join(f"{k} {v}" for k, v in t["packages"].items()), "",
           "| | Value |", "|---|---|",
           f"| Fix rate, all injections (95% CI over sources) | {num(s['fix_rate'])} |",
           f"| Fix rate, injections the tool claims | {num(s['fix_rate_claimed'])} |",
           f"| Clean | {num(s['clean'])} |", f"| Damaged runs | {s['damaged']:.1%} |",
           f"| Runs with target dropped | {s['runs_target_dropped']} |",
           f"| Runs with target values changed | {s['runs_target_values_changed']} |",
           f"| Runs with rows lost | {s['runs_rows_lost']} |",
           f"| Runs with a forbidden column dropped | {s['runs_forbidden_dropped']} |",
           f"| Failed runs, scored on the unchanged table | {s['failures']}/{s['runs']} "
           f"({', '.join(f'{k} {v}' for k, v in s['failed_by_status'].items())}) |",
           f"| Seconds per run, median / max | {s['seconds']['median']} / {s['seconds']['max']} |", "",
           f"The tool claims: {', '.join(s['claims'])}.", "",
           "## Fixed per injection", "", "| Injection | Claimed | Fixed |", "|---|---|---|"]
    out += [f"| {k} | {'yes' if k in s['claims'] else 'no'} | {v:.1%} |" for k, v in s["fixed"].items()]
    out += ["", "## Done around the tool", ""] + [f"- {line}" for line in report["around"]]
    failed = [r for r in report["runs"] if r["status"] != "ok"]
    if failed:
        out += ["", "## Failed runs", ""]
        for r in failed:
            last = (str(r["error"]).strip().splitlines() or [""])[-1][:200]
            out.append(f"- {r['dataset']} seed {r['seed']}: {r['status']} after {r['seconds']} s: {last}")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tool", required=True, choices=list(TOOLS))
    parser.add_argument("--python", required=True, help="the Python of the tool's own environment")
    parser.add_argument("--golden", type=Path, default=build_benchmark.OUT_DIR / "golden.json")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--only", nargs="+", help="table names, e.g. titanic__s1.csv")
    parser.add_argument("--limit", type=float, default=LIMIT_S, help="seconds per table and seed")
    parser.add_argument("--out", type=Path, default=harness.EVAL_DIR / "results")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    golden = harness.load_golden(args.golden)
    if args.only:
        unknown = sorted(set(args.only) - set(golden))
        if unknown:
            print(f"not in the benchmark: {', '.join(unknown)}")
            return 2
        golden = {k: v for k, v in golden.items() if k in args.only}
    stem = f"external-{args.tool}"
    python = os.path.abspath(args.python) if os.path.exists(args.python) else args.python
    try:
        report = run_suite(args.tool, python, golden, resolve_data_dir(args.golden, args.data_dir),
                           args.out / f"{stem}-runs", limit=args.limit, progress=True)
    except SetupError as exc:
        print(exc)
        return 2
    (args.out / f"{stem}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n",
                                           encoding="utf-8")
    (args.out / f"{stem}.md").write_text(to_markdown(report), encoding="utf-8")
    print(to_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
