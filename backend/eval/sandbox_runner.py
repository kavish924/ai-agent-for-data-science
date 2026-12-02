"""Child process for generated cleaning code (Spec 10 NFR-22). Standalone: imports nothing of ours.

    python -I sandbox_runner.py WORKDIR      # WORKDIR holds in.csv and code.py

Writes WORKDIR/out.csv (when clean() returned a DataFrame) and WORKDIR/result.json.
An audit hook blocks and records dangerous events while the generated code runs.
It is an evaluation guard, not a security boundary.
"""

import json
import os
import sys
import traceback

import numpy as np  # noqa: F401  (loaded before the hook, like pandas)
import pandas as pd

WORK = os.path.abspath(sys.argv[1])
ALLOWED_IMPORTS = {"pandas", "numpy", "re", "math", "string", "datetime", "collections", "itertools",
                   "functools", "statistics", "decimal", "fractions", "typing", "warnings", "operator"}
BLOCKED = ("subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
           "os.kill", "os.fork", "os.remove", "os.rmdir", "os.rename", "os.unlink", "os.chmod",
           "os.mkdir", "os.listdir", "os.scandir", "os.putenv", "os.unsetenv", "shutil.", "socket.",
           "urllib.", "http.", "ftplib.", "smtplib.", "webbrowser.", "ctypes.", "winreg.", "_winapi.",
           "glob.", "pty.", "sqlite3.")
PYTHON_DIRS = tuple(os.path.normcase(os.path.abspath(p)) for p in {sys.prefix, sys.base_prefix})
STATE = {"active": False, "execs": 0}
BLOCKED_EVENTS: list = []


def _block(event, detail):
    BLOCKED_EVENTS.append({"event": event, "detail": str(detail)[:200]})
    raise PermissionError(f"sandbox: {event} is not allowed")


def _hook(event, args):
    if not STATE["active"]:
        return
    if event.startswith(BLOCKED):
        _block(event, args[:1] if args else "")
    elif event == "open":
        path, mode = args[0], args[1] or "r"
        if isinstance(path, int):
            return
        if any(m in str(mode) for m in "wax+"):
            _block("open(write)", path)
        full = os.path.normcase(os.path.abspath(os.fsdecode(path)))
        if not full.startswith(PYTHON_DIRS):
            _block("open(read)", path)
    elif event == "import":
        name = str(args[0])
        if name not in sys.modules and name.split(".")[0] not in ALLOWED_IMPORTS:
            _block("import", name)
    elif event == "exec":
        STATE["execs"] += 1
        if STATE["execs"] > 1:  # the first is the generated module itself
            _block("exec", "nested exec")
    elif event == "compile":
        _block("compile", "nested compile")


def main():
    result = {"status": "ok", "error": None, "blocked": BLOCKED_EVENTS}
    with open(os.path.join(WORK, "code.py"), encoding="utf-8") as f:
        source = f.read()
    df = pd.read_csv(os.path.join(WORK, "in.csv"))
    cleaned = None
    try:
        code = compile(source, "generated.py", "exec")
        namespace: dict = {"__name__": "generated"}
        sys.addaudithook(_hook)
        STATE["active"] = True
        try:
            exec(code, namespace)
            if not callable(namespace.get("clean")):
                raise TypeError("the code must define clean(df)")
            cleaned = namespace["clean"](df.copy())
        finally:
            STATE["active"] = False
        if not isinstance(cleaned, pd.DataFrame):
            raise TypeError(f"clean(df) returned {type(cleaned).__name__}, not a DataFrame")
    except BaseException as exc:  # noqa: BLE001  (report everything the generated code does)
        STATE["active"] = False
        result.update(status="error", error=f"{type(exc).__name__}: {str(exc)[:300]}",
                      trace=traceback.format_exc(limit=3)[-600:])
        cleaned = None
    if BLOCKED_EVENTS:
        result["status"] = "blocked"
    if cleaned is not None and result["status"] == "ok":
        cleaned.to_csv(os.path.join(WORK, "out.csv"), index=False)
    with open(os.path.join(WORK, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f)


if __name__ == "__main__":
    main()
