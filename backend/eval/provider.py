"""Which model the paper evals call: Gemini, or a local model through Ollama (Spec 10 NFR-26).

The app never uses Ollama; this lives in eval/ so that stays true. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from app.config import settings
from app.llm.client import LLMClient, LLMError, LLMResponse

from .llm_cache import PatientLLM

OLLAMA_URL = "http://127.0.0.1:11434"  # not "localhost": Windows tries IPv6 first, Ollama listens on IPv4
NUM_CTX = 24576  # the widest benchmark table needs about 16,200 prompt tokens
TIMEOUT_S = 300.0  # the first call also loads the model into the GPU
GEMINI_INTERVAL_S = 5.0  # free-tier pacing

_open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open  # a local server: no proxy


class SetupError(Exception):
    """The run cannot start; the message tells the user what to do."""


def slug(model: str) -> str:
    """A model tag as part of a file name; Windows forbids ':' and '/' (AC-48)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", model)


class OllamaClient:
    """JSON-mode Ollama calls at temperature 0 with a pinned seed, like the Gemini adapter."""

    def __init__(self, *, model: str, seed: int, num_ctx: int = NUM_CTX, url: str = OLLAMA_URL,
                 timeout_s: float = TIMEOUT_S) -> None:
        self.model, self.seed, self.num_ctx = model, seed, num_ctx
        self.url, self.timeout_s = url.rstrip("/"), timeout_s

    def generate_json(self, *, system: str, prompt: str) -> LLMResponse:
        try:
            answer = self.request("/api/chat", {
                "model": self.model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "stream": False,
                "format": "json",
                "think": False,
                "truncate": False,  # a prompt that does not fit is an error, never cut
                "shift": False,
                "options": {"temperature": 0, "seed": self.seed, "num_ctx": self.num_ctx},
            })
        except urllib.error.HTTPError as exc:
            too_long = exc.code == 400 and re.search(rb"context (length|size)", exc.read())
            raise LLMError(f"prompt does not fit num_ctx={self.num_ctx}" if too_long
                           else f"ollama HTTP error {exc.code}", status=exc.code) from exc
        except (OSError, ValueError) as exc:  # refused, timeout, broken body
            raise LLMError(f"ollama call failed: {type(exc).__name__}") from exc
        text = (answer.get("message") or {}).get("content")
        if not isinstance(text, str):
            raise LLMError("ollama returned no message")
        # An empty or cut-off text is the model's own failure: the caller's JSON check counts it.
        return LLMResponse(text=text, model=self.model, prompt_tokens=answer.get("prompt_eval_count"),
                           output_tokens=answer.get("eval_count"))

    def request(self, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.url + path, data=data,
                                         headers={"Content-Type": "application/json"})
        with _open(request, timeout=self.timeout_s) as response:
            return json.loads(response.read())


def check_ollama(client: OllamaClient, cache_dir: Path) -> None:
    """Stop early if the model is not ready, and pin its build next to the cached answers (AC-46/47)."""
    try:
        version = client.request("/api/version")["version"]
        models = {m["name"]: m for m in client.request("/api/tags")["models"]}
    except (OSError, ValueError, KeyError) as exc:
        raise SetupError(f"Ollama is not answering at {client.url}: start it, then run this again") from exc
    model = models.get(client.model)
    if model is None:
        raise SetupError(f"{client.model} is not installed: run  ollama pull {client.model}")
    details = model.get("details") or {}
    path = cache_dir / "runtime" / f"{slug(client.model)}.json"
    record = {"model": client.model, "digest": model["digest"],
              "quantization": details.get("quantization_level"), "parameters": details.get("parameter_size"),
              "num_ctx": client.num_ctx, "seed": client.seed, "ollama_versions": [version]}
    if path.exists():
        known = json.loads(path.read_text(encoding="utf-8"))
        changed = [f"{k} {known[k]} -> {record[k]}" for k in ("digest", "num_ctx", "seed")
                   if known[k] != record[k]]
        if changed:
            raise SetupError(f"the cached answers of {client.model} come from another setup "
                             f"({'; '.join(changed)}). Restore it, or use a new --cache folder")
        record["ollama_versions"] = list(dict.fromkeys([*known["ollama_versions"], version]))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--provider", choices=("gemini", "ollama"), default="gemini",
                        help="with --live: which provider answers (NFR-26)")
    parser.add_argument("--model", help="with --provider ollama: the model tag, e.g. "
                                        "qwen2.5:14b-instruct-q4_K_M")
    parser.add_argument("--num-ctx", type=int, default=NUM_CTX, help="Ollama context window in tokens")
    parser.add_argument("--ollama-url", default=OLLAMA_URL)


def live_llm(args: argparse.Namespace) -> LLMClient:
    """The provider of a --live run, with patient retries; SetupError if it cannot start."""
    client: LLMClient
    if args.provider == "ollama":
        if not args.model:
            raise SetupError("--provider ollama needs --model TAG (see `ollama list`)")
        if not args.cache:
            raise SetupError("--provider ollama needs --cache")
        client = OllamaClient(model=args.model, seed=settings.random_seed, num_ctx=args.num_ctx,
                              url=args.ollama_url)
        if not args.replay_only:
            check_ollama(client, args.cache)
    else:
        if args.model:
            raise SetupError("--model is for --provider ollama; the Gemini model is GEMINI_MODEL in .env")
        if not settings.gemini_configured:
            raise SetupError("--live needs a configured Gemini (see .env.example)")
        from app.llm.gemini import GeminiClient

        client = GeminiClient.from_settings(settings)
    settings.llm_retry_backoff_s = 0.0  # PatientLLM does the waiting; a cache miss needs none
    return PatientLLM(client)


def interval(args: argparse.Namespace) -> float:
    """Seconds between calls: only Gemini's free tier needs a pause by default."""
    if args.min_interval is not None:
        return args.min_interval
    return 0.0 if args.provider == "ollama" else GEMINI_INTERVAL_S
