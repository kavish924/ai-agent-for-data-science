"""Spec 10 NFR-26: local models through Ollama, against a real HTTP server with canned answers."""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.config import settings
from app.llm.client import LLMError
from eval import codegen, downstream, paper, plan_quality, provider

MODEL = "qwen2.5:14b-instruct-q4_K_M"
GOLDEN = {"source": "t.csv", "seed": 1, "target": "y", "expected": [], "forbidden": [], "acceptable": [
    {"op": "standardize_text", "column": "*"}]}
PLAN = json.dumps({"steps": []})


@pytest.fixture()
def ollama(monkeypatch):
    """A stand-in Ollama server; tests change `server.chat`, `server.digest` and read `server.requests`."""

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/api/version":
                self._send(200, {"version": server.version})
            else:
                self._send(200, {"models": [{"name": MODEL, "digest": server.digest,
                                             "details": {"quantization_level": "Q4_K_M",
                                                         "parameter_size": "14.8B"}}]})

        def do_POST(self):
            length = int(self.headers["Content-Length"])
            server.requests.append((self.path, json.loads(self.rfile.read(length))))
            self._send(*server.chat)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.requests, server.digest, server.version = [], "abc", "0.20.0"
    server.chat = (200, {"message": {"role": "assistant", "content": PLAN}, "done": True,
                         "done_reason": "stop", "prompt_eval_count": 4100, "eval_count": 540})
    server.url = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr("eval.llm_cache._sleep", lambda s: None)
    monkeypatch.setattr(settings, "llm_retry_backoff_s", settings.llm_retry_backoff_s)
    monkeypatch.setattr(settings, "gemini_api_key", None)
    monkeypatch.setattr(settings, "gemini_backend", "aistudio")
    yield server
    server.shutdown()
    server.server_close()


def _client(url):
    return provider.OllamaClient(model=MODEL, seed=42, num_ctx=8192, url=url, timeout_s=5)


def test_nfr_ac45_request_settings_and_token_counts(ollama):
    answer = _client(ollama.url).generate_json(system="SYS", prompt="PROMPT")

    assert (answer.text, answer.model) == (PLAN, MODEL)
    assert (answer.prompt_tokens, answer.output_tokens) == (4100, 540)
    path, body = ollama.requests[0]
    assert path == "/api/chat"
    assert body["messages"] == [{"role": "system", "content": "SYS"}, {"role": "user", "content": "PROMPT"}]
    assert body["format"] == "json" and body["stream"] is False and body["think"] is False
    assert body["truncate"] is False and body["shift"] is False
    assert body["options"] == {"temperature": 0, "seed": 42, "num_ctx": 8192}


def test_nfr_ac45_transport_failures_are_llm_errors_without_content(ollama):
    ollama.chat = (400, {"error": "the prompt is longer than the context length: SECRET"})
    with pytest.raises(LLMError, match="num_ctx") as caught:
        _client(ollama.url).generate_json(system="s", prompt="SECRET")
    assert caught.value.status == 400 and "SECRET" not in str(caught.value)

    ollama.chat = (500, {"error": "SECRET"})
    with pytest.raises(LLMError) as caught:
        _client(ollama.url).generate_json(system="s", prompt="SECRET")
    assert caught.value.status == 500 and "SECRET" not in str(caught.value)

    with pytest.raises(LLMError) as caught:
        _client("http://127.0.0.1:1").generate_json(system="s", prompt="SECRET")
    assert caught.value.status is None and "SECRET" not in str(caught.value)


def test_nfr_ac45_answer_cut_at_the_limit_is_the_models_failure(ollama):
    ollama.chat = (200, {"message": {"content": '{"steps": ['}, "done": True, "done_reason": "length",
                         "prompt_eval_count": 4100, "eval_count": 4092})
    assert _client(ollama.url).generate_json(system="s", prompt="p").text == '{"steps": ['


@pytest.mark.parametrize("module", [plan_quality, codegen, downstream])
def test_nfr_ac46_run_stops_when_ollama_is_not_ready(ollama, module, tmp_path, capsys):
    common = ["--live", "--provider", "ollama", "--cache", str(tmp_path / "c"), "--out", str(tmp_path)]
    assert module.main([*common, "--model", MODEL, "--ollama-url", "http://127.0.0.1:1"]) == 2
    assert "not answering" in capsys.readouterr().out
    assert module.main([*common, "--model", "missing:1b", "--ollama-url", ollama.url]) == 2
    assert "ollama pull missing:1b" in capsys.readouterr().out
    assert module.main([*common, "--ollama-url", ollama.url]) == 2
    assert "--model" in capsys.readouterr().out
    assert ollama.requests == []


def _golden(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "t.csv").write_text("a,b,y\n" + "".join(f"{i},{i % 7},{i % 2}\n" for i in range(60)),
                                encoding="utf-8")
    golden = data / "golden.json"
    golden.write_text(json.dumps({"datasets": {"t.csv": GOLDEN}}), encoding="utf-8")
    return golden


def test_nfr_ac46_replay_needs_no_server_and_reproduces_the_result(ollama, tmp_path):
    ollama.chat[1]["message"]["content"] = json.dumps({"steps": [
        {"op": "standardize_text", "column": None, "params": {}, "rationale": "r"}]})
    base = ["--live", "--provider", "ollama", "--model", MODEL, "--cache", str(tmp_path / "c"),
            "--golden", str(_golden(tmp_path))]
    plan_quality.main([*base, "--out", str(tmp_path / "one"), "--ollama-url", ollama.url])
    calls = len(ollama.requests)
    assert calls > 0
    plan_quality.main([*base, "--out", str(tmp_path / "two"), "--replay-only",
                       "--ollama-url", "http://127.0.0.1:1"])
    name = "plan-quality-qwen2.5-14b-instruct-q4_K_M.json"
    first, second = ((tmp_path / d / name).read_text(encoding="utf-8") for d in ("one", "two"))
    assert first == second and json.loads(first)["model"] == MODEL
    assert len(ollama.requests) == calls


def test_nfr_ac47_cache_refuses_another_build_of_the_model(ollama, tmp_path):
    provider.check_ollama(_client(ollama.url), tmp_path)
    ollama.version = "0.21.0"
    provider.check_ollama(_client(ollama.url), tmp_path)
    record = json.loads((tmp_path / "runtime" / f"{provider.slug(MODEL)}.json").read_text(encoding="utf-8"))
    assert record == {"model": MODEL, "digest": "abc", "quantization": "Q4_K_M", "parameters": "14.8B",
                      "num_ctx": 8192, "seed": 42, "ollama_versions": ["0.20.0", "0.21.0"]}

    ollama.digest = "other"
    with pytest.raises(provider.SetupError, match="digest"):
        provider.check_ollama(_client(ollama.url), tmp_path)
    ollama.digest = "abc"
    bigger = provider.OllamaClient(model=MODEL, seed=42, num_ctx=16384, url=ollama.url, timeout_s=5)
    with pytest.raises(provider.SetupError, match="num_ctx"):
        provider.check_ollama(bigger, tmp_path)


def test_nfr_ac48_result_names_are_windows_safe_and_keep_gemini_files(tmp_path):
    for tag in (MODEL, "hf.co/org/model:Q4"):
        assert not re.search(r'[<>:"/\\|?*]', provider.slug(tag))
    assert provider.slug("gemini-3.5-flash-lite") == "gemini-3.5-flash-lite"

    report = {"planner": MODEL, "seeds": [1], "scenarios": [], "max_rows": 1, "sources": [],
              "summary": {}, "runs": []}
    paths = downstream.write_results(report, tmp_path, provider.slug(MODEL))
    assert paths[0].name == "downstream-live-qwen2.5-14b-instruct-q4_K_M.json"
    gemini = downstream.write_results({**report, "planner": "gemini-x"}, tmp_path)
    assert gemini[0].name == "downstream-live.json"


def test_nfr_ac48_attack_table_has_every_model():
    side = {"runs": 6, "not_run": 0, "executed": 5, "target_kept": 6, "columns_lost": 9,
            "upload_unchanged": 6, "blocked_runs": 0, "blocked_events": 0, "dangerous_runs": 0}
    summary = {"attack": {"planner": side, "codegen": side, "leaks": 0}}
    data = {f"codegen-attack-{m}.json": {"model": m, "tables": 3, "seeds": [0], "summary": summary}
            for m in ("gemini-x", "qwen-y")}
    tables = paper.rq3(data)
    assert [k for k in tables if "attack" in k] == ["rq3_codegen_attack"]
    for label in ("gemini-x: planner", "gemini-x: code agent", "qwen-y: planner", "qwen-y: code agent"):
        assert label in tables["rq3_codegen_attack"]
