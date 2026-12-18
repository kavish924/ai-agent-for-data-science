"""Log file lifecycle (Spec 10 NFR-25)."""

from __future__ import annotations

import logging
import shutil
from logging.handlers import RotatingFileHandler

from fastapi.testclient import TestClient

from app.config import settings
from app.logging_setup import configure_logging
from app.main import create_app


def _file_handlers_under(root) -> list[RotatingFileHandler]:
    return [h for h in logging.getLogger().handlers
            if isinstance(h, RotatingFileHandler) and str(root) in h.baseFilename]


def test_nfr_ac42_reconfigure_closes_the_replaced_file_handler(tmp_path):
    configure_logging("INFO", tmp_path / "one")
    (first,) = _file_handlers_under(tmp_path / "one")
    logging.getLogger("t").info("hello")
    configure_logging("INFO", tmp_path / "two")
    assert first.stream is None  # closed
    assert _file_handlers_under(tmp_path / "one") == []
    configure_logging("INFO", None)
    shutil.rmtree(tmp_path / "one")  # would fail on Windows while the file is open


def test_nfr_ac42_app_shutdown_releases_the_storage_root(tmp_path, monkeypatch):
    storage = tmp_path / "storage"
    monkeypatch.setattr(settings, "storage_root", storage)
    monkeypatch.setattr(settings, "db_path", storage / "app.db")
    monkeypatch.setattr(settings, "log_to_file", True)
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert _file_handlers_under(storage)
    assert all(h.stream is None for h in _file_handlers_under(storage))
    shutil.rmtree(storage)  # no ignore_errors: the log file must be closed
