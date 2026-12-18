"""Reproducible Python script (Spec 08 FR-RP-20, Spec 09 FR-AP-26)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from app.config import settings
from app.storage import artifacts

SAMPLES = Path(__file__).resolve().parents[3] / "samples"

# Every whitelisted op and every param value class, on data that exercises the edge cases:
# comma numbers, unreadable values, mixed dates, spacing, boolean words, ties for mode.
ALL_OPS_CSV = (
    "id,amount,when,city,flag,cnt,grade,note\n"
    '1,"1,000",2024-01-05,  New   York ,yes,3,a,x\n'
    "2,2.5,05/02/2024,boston,no,,b,y\n"
    "3,n/a,not a date,Boston  ,Y,5,a,\n"
    "4,,2024-03-01,  chicago,n,7,,z\n"
    '5,"12,500",,CHICAGO,yes,,c,x\n'
    "6,3,2024-04-09,new york,no,2,a,y\n"
    "6,3,2024-04-09,new york,no,2,a,y\n"
    "8,4.75,2024-05-30,Boston,yes,9,b,z\n"
)
ALL_OPS_PLAN = [
    {"op": "drop_duplicates", "column": None, "params": {}},
    {"op": "impute", "column": "amount", "params": {"strategy": "median"}},
    {"op": "clip_outliers", "column": "amount", "params": {"method": "iqr", "factor": 1.0}},
    {"op": "impute", "column": "cnt", "params": {"strategy": "mean"}},
    {"op": "impute", "column": "grade", "params": {"strategy": "mode"}},
    {"op": "impute", "column": "note", "params": {"strategy": "constant", "value": "none"}},
    {"op": "parse_datetime", "column": "when", "params": {}},
    {"op": "standardize_text", "column": "city", "params": {"ops": ["trim", "collapse_spaces", "lowercase"]}},
    {"op": "cast_type", "column": "flag", "params": {"to": "bool"}},
    {"op": "cast_type", "column": "cnt", "params": {"to": "float"}},
    {"op": "cast_type", "column": "id", "params": {"to": "int"}},
    {"op": "cast_type", "column": "grade", "params": {"to": "category"}},
    {"op": "cast_type", "column": "note", "params": {"to": "str"}},
    {"op": "drop_column", "column": None, "params": {"columns": ["note"]}},
]


def _run_plan(client, name: str, raw: bytes, steps: list[dict] | None) -> str:
    sid = client.post("/api/v1/sessions", files={"file": (name, raw, "text/csv")}).json()["id"]
    base = f"/api/v1/sessions/{sid}"
    created = client.post(f"{base}/plan", json={"steps": steps} if steps is not None else None)
    assert created.status_code == 201, created.json()
    review = {"steps": [{**s, "status": "approved"} for s in created.json()["steps"]]}
    assert client.post(f"{base}/plan/approve", json=review).status_code == 200
    assert client.post(f"{base}/execute").status_code == 202
    assert client.get(base).json()["state"] == "executed", client.get(base).json()
    return sid


def _reproduce(client, sid: str, tmp_path: Path, input_path: Path | None = None):
    script = client.get(f"/api/v1/sessions/{sid}/reproduce.py")
    assert script.status_code == 200
    path = tmp_path / f"reproduce_{sid}.py"
    path.write_bytes(script.content)
    source = input_path or artifacts.upload_path(settings.storage_root, sid)
    out = tmp_path / f"out_{sid}.csv"
    done = subprocess.run([sys.executable, str(path), str(source), "-o", str(out)],
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return out, done


def _cleaned(client, sid: str) -> bytes:
    response = client.get(f"/api/v1/sessions/{sid}/cleaned.csv")
    assert response.status_code == 200
    return response.content


def test_rp_ac15_every_op_reproduces_byte_identical(client, tmp_path):
    sid = _run_plan(client, "all_ops.csv", ALL_OPS_CSV.encode(), ALL_OPS_PLAN)
    out, _ = _reproduce(client, sid, tmp_path)
    assert out.read_bytes() == _cleaned(client, sid)


@pytest.mark.parametrize("name", ["titanic.csv", "housing.csv", "telco_churn.csv"])
def test_rp_ac15_samples_with_offline_plan_reproduce(client, tmp_path, monkeypatch, name):
    monkeypatch.setattr(settings, "llm_provider", "offline")
    sid = _run_plan(client, name, (SAMPLES / name).read_bytes(), None)
    out, _ = _reproduce(client, sid, tmp_path)
    assert out.read_bytes() == _cleaned(client, sid)


def test_rp_ac15_on_invalid_null_cast_reproduces(client, tmp_path):
    # Spec 05 FR-EX-14 inside the shared ops: a blank cell becomes null, then gets imputed
    rows = [str(v) for v in range(1, 12)] + [" "]
    raw = ("amount,label\n" + "\n".join(f"{v},x{i}" for i, v in enumerate(rows))).encode()
    steps = [{"op": "cast_type", "column": "amount", "params": {"to": "float", "on_invalid": "null"}},
             {"op": "impute", "column": "amount", "params": {"strategy": "median"}}]
    sid = _run_plan(client, "blanks.csv", raw, steps)
    out, _ = _reproduce(client, sid, tmp_path)
    assert out.read_bytes() == _cleaned(client, sid)
    assert b"6.0" in out.read_bytes()  # the blank was nulled and filled with the median


def test_rp_ac15_code_like_column_name_is_data(client, tmp_path):
    evil = 'x"); import os; os.remove("p"); ("'
    header = '"' + evil.replace('"', '""') + '",b'
    raw = (header + "\n  alpha ,2\nbeta,\n gamma,4\n").encode()
    steps = [{"op": "standardize_text", "column": evil, "params": {"ops": ["trim"]}},
             {"op": "impute", "column": "b", "params": {"strategy": "constant", "value": 0}}]
    sid = _run_plan(client, "evil.csv", raw, steps)
    script = client.get(f"/api/v1/sessions/{sid}/reproduce.py").text
    import ast

    imported = {alias.name for node in ast.walk(ast.parse(script))
                if isinstance(node, ast.Import | ast.ImportFrom)
                for alias in node.names} | {node.module for node in ast.walk(ast.parse(script))
                                             if isinstance(node, ast.ImportFrom)}
    assert imported <= {"__future__", "annotations", "argparse", "hashlib", "json", "sys",
                        "pathlib", "Path", "typing", "Any", "pandas"}  # the name stayed data
    out, _ = _reproduce(client, sid, tmp_path)
    assert out.read_bytes() == _cleaned(client, sid)


def test_rp_ac15_other_input_prints_a_hash_warning(client, tmp_path):
    sid = _run_plan(client, "all_ops.csv", ALL_OPS_CSV.encode(), ALL_OPS_PLAN)
    other = tmp_path / "other.csv"
    other.write_bytes(ALL_OPS_CSV.replace("8,4.75", "9,4.75").encode())
    _, done = _reproduce(client, sid, tmp_path, input_path=other)
    assert "differs from the original upload" in done.stderr


def test_rp_ac15_script_is_deterministic(client):
    sid = _run_plan(client, "all_ops.csv", ALL_OPS_CSV.encode(), ALL_OPS_PLAN)
    first = client.get(f"/api/v1/sessions/{sid}/reproduce.py").content
    assert first == client.get(f"/api/v1/sessions/{sid}/reproduce.py").content
    assert b"pandas" in first and b"generated" in first.lower()


def test_rp_ac15_script_runs_the_executor_own_code(client):
    import inspect

    from app.services import cleaning_ops

    sid = _run_plan(client, "all_ops.csv", ALL_OPS_CSV.encode(), ALL_OPS_PLAN)
    script = client.get(f"/api/v1/sessions/{sid}/reproduce.py").text
    assert inspect.getsource(cleaning_ops.apply_step) in script
    assert inspect.getsource(cleaning_ops._cast) in script


def test_ap_ac15_reproduce_404_before_run_then_python(client):
    raw = (SAMPLES / "titanic.csv").read_bytes()
    sid = client.post("/api/v1/sessions", files={"file": ("titanic.csv", raw, "text/csv")}).json()["id"]
    before = client.get(f"/api/v1/sessions/{sid}/reproduce.py")
    assert before.status_code == 404
    assert before.json()["error"]["code"] == "script_not_ready"
    sid = _run_plan(client, "titanic.csv", raw, [{"op": "drop_duplicates", "column": None, "params": {}}])
    after = client.get(f"/api/v1/sessions/{sid}/reproduce.py")
    assert after.status_code == 200
    assert after.headers["content-type"].startswith("text/x-python")
    assert 'filename="reproduce_titanic.py"' in after.headers["content-disposition"]
