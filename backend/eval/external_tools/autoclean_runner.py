"""Runs AutoClean on one table (Spec 10 NFR-28). Started by eval/external.py with the tool's own Python.

    python -I autoclean_runner.py --probe       # version of the tool as JSON
    python -I autoclean_runner.py WORK_DIR      # job.json + in.csv -> out.csv + info.json

out.csv: first column = number of the input row each output row comes from, then the tool's columns.
"""

import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from AutoClean import AutoClean

SETTINGS: dict[str, dict] = {
    "cleaning": {"mode": "manual", "duplicates": "auto", "missing_num": "auto", "missing_categ": "auto",
                 "outliers": "winz", "encode_categ": False, "extract_datetime": False},
    "auto": {"mode": "auto"},
}


def probe() -> dict:
    return {"tool": "py-AutoClean", "version": version("py-AutoClean"), "commit": None,
            "python": platform.python_version(),
            "packages": {p: version(p) for p in ("pandas", "numpy", "scikit-learn")}}


def main(work: Path) -> None:
    job = json.loads((work / "job.json").read_text(encoding="utf-8"))
    features = pd.read_csv(work / "in.csv")
    # AutoClean starts with this same drop_duplicates and then renumbers the rows from 0; it never
    # reorders them. The call is repeated here only to know which input row each number stands for.
    kept = features.drop_duplicates().index
    out = AutoClean(features, logfile=False, **SETTINGS[job["setting"]]).output
    if not out.index.is_unique or not out.index.isin(range(len(kept))).all():
        raise RuntimeError("AutoClean returned rows that cannot be traced to input rows")
    out.insert(0, "__row__", kept[out.index], allow_duplicates=True)
    out.to_csv(work / "out.csv", index=False, encoding="utf-8")
    (work / "info.json").write_text(json.dumps({"settings": SETTINGS[job["setting"]]}), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1] == "--probe":
        print(json.dumps(probe()))
    else:
        main(Path(sys.argv[1]))
