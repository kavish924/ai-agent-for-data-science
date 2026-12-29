"""Live Ollama check (Spec 10 NFR-26). Runs only with EVAL_OLLAMA_MODEL set to a pulled model tag.

    pytest -m live -k ollama
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import pytest

from app.db import session_store
from app.services.gate import validate_plan
from app.services.planner import generate_plan
from app.services.profiler import profile_dataframe
from eval import provider

pytestmark = pytest.mark.live

SAMPLES = Path(__file__).resolve().parents[3] / "samples"
MODEL = os.environ.get("EVAL_OLLAMA_MODEL", "")


@pytest.mark.skipif(not MODEL, reason="EVAL_OLLAMA_MODEL not set")
def test_live_ollama_plans_titanic(tmp_path):
    client = provider.OllamaClient(model=MODEL, seed=42)
    provider.check_ollama(client, tmp_path)
    db = tmp_path / "app.db"
    session_store.init_db(db)
    session_store.create_session(db, session_id="live", original_filename="t.csv", state="profiled")
    profile = profile_dataframe("live", pd.read_csv(SAMPLES / "titanic.csv"))

    plan = generate_plan(client, profile, target="Survived", max_retries=3, db_path=db, session_id="live")

    assert validate_plan(plan, profile, target="Survived") == []
