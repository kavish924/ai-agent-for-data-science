# Running the paper evaluation with local models (Ollama)

Guide for the evaluation machine (*Nebula7*: i9-14900KS, 32 GB RAM, RTX 5070 Ti 16 GB, Windows 11).
Code is written on the development laptop; this machine only installs Ollama, runs the evals and
pushes the LLM cache and results back to GitHub.

> **Status.** Parts 1 to 3 work today. Part 4 needs the Ollama client and the `--provider ollama`
> flag (branch `m9c-referee-fixes`, plan item A). Until that is pushed, stop after Part 3.

All commands are PowerShell.

## Part 1. GPU driver

1. Install the latest NVIDIA Game Ready or Studio driver for the RTX 5070 Ti from nvidia.com
   (RTX 50-series cards need a recent driver), then restart.
2. Check the card and its memory:

   ```powershell
   nvidia-smi
   ```

   It must list the RTX 5070 Ti with about 16 GB (16303 MiB or similar). If it shows about 12 GB, the
   card is a plain RTX 5070: use the smaller models in Part 2.

## Part 2. Ollama and the models

1. Install Ollama: download `OllamaSetup.exe` from <https://ollama.com/download> and run it, or

   ```powershell
   winget install Ollama.Ollama
   ```

   Ollama then runs in the background (tray icon) and listens on `http://localhost:11434`.
2. Optional: keep models on a drive with space (each model is 5 to 10 GB). Set this *before* pulling:

   ```powershell
   setx OLLAMA_MODELS "D:\ollama\models"
   ```

3. One request at a time, so outputs and timings are stable:

   ```powershell
   setx OLLAMA_NUM_PARALLEL 1
   ```

   After any `setx`, quit Ollama from the tray icon and start it again from the Start menu.
4. Check the install:

   ```powershell
   ollama --version
   ```

5. Pull the models. Check on <https://ollama.com/library> that the exact tags exist on the day you
   install, and always pull a tag that names the quantization, so the model is pinned:

   | Role | 16 GB card | 12 GB card |
   |---|---|---|
   | Main model (all RQs) | a ~14B instruct model, e.g. `qwen2.5:14b-instruct-q4_K_M` | a 7-8B instruct model, e.g. `qwen2.5:7b-instruct-q4_K_M` |
   | Second family (RQ1, RQ3) | an 8-12B model from another vendor, e.g. `llama3.1:8b-instruct-q4_K_M` or a Gemma 3 12B tag | the same 8B model |

   ```powershell
   ollama pull qwen2.5:14b-instruct-q4_K_M
   ollama pull llama3.1:8b-instruct-q4_K_M
   ```

6. Check that each model runs entirely on the GPU:

   ```powershell
   ollama run qwen2.5:14b-instruct-q4_K_M "Reply with the word ok."
   ollama ps
   ```

   The `PROCESSOR` column must say `100% GPU`. A CPU share means the model is too big: use a smaller
   one. Do the same for the second model.
7. Check the JSON mode and a context large enough for the planner prompt (about 4,100 tokens).
   Ollama's default context can be smaller and cuts long prompts silently, so the eval always sets
   `num_ctx` to 8192:

   ```powershell
   $body = '{"model":"qwen2.5:14b-instruct-q4_K_M","stream":false,"format":"json","options":{"temperature":0,"seed":42,"num_ctx":8192},"messages":[{"role":"user","content":"Return a JSON object with a key ok set to true."}]}'
   Invoke-RestMethod -Uri http://localhost:11434/api/chat -Method Post -Body $body -ContentType "application/json"
   ```

   The answer's `message.content` must be JSON such as `{"ok": true}`.
8. Record the versions for the paper (they go in the result files too):

   ```powershell
   ollama --version
   ollama list
   ```

## Part 3. The project

1. Install Git, Python 3.11 or newer, and the GitHub CLI if they are missing.
2. Clone the repository and check out the evaluation branch:

   ```powershell
   git clone https://github.com/kavish924/ai-agent-for-data-science.git
   cd ai-agent-for-data-science
   git checkout m9c-referee-fixes
   ```

3. Set up the backend:

   ```powershell
   cd backend
   python -m venv .venv
   .venv\Scripts\pip install -e ".[dev]"
   ```

4. Fetch the OpenML datasets and build the benchmark (same seeds as the paper, so the files are
   byte-identical to the laptop's):

   ```powershell
   .venv\Scripts\python -m eval.fetch_datasets
   .venv\Scripts\python -m eval.build_benchmark --samples --manifest --seeds 1 2 3
   ```

5. Check that the setup works with no model at all:

   ```powershell
   .venv\Scripts\python -m pytest -m "not live"
   ```

   No `.env` and no Gemini key are needed for local models.

## Part 4. Running the evaluation (after plan item A is pushed)

Every run goes through the answer cache in `backend/eval/cache/`, which is tracked in git: an
interrupted run resumes where it stopped, and every answer can later be replayed on the laptop with
no model.

1. **Smoke test** (2 tables): the live Ollama test, `pytest -m live -k ollama`.
2. **Pilot**: plan 5 tables once with the main model and note the time per table. The estimate is
   about 10 s per plan call, so RQ1 (57 tables x 3 runs) takes about 30 to 40 minutes and all RQs
   2 to 4 hours per model; adjust from the pilot.
3. **Runs**, in this order for each model (exact commands are added with plan item A):
   1. RQ1 plan quality, 3 runs per table
   2. RQ3 code agent, then the attack on 19 tables x seeds 0 1 2
   3. RQ5 ablations: `no_retry`, `no_gate`, `sample_rows`
   4. New experiments: attack with the Gate off and with target-aimed payloads, the shifted
      benchmark, the code agent with the operation menu
   5. RQ2 downstream utility (main model only; it also trains models on the CPU)
4. **After each step**, push the answers and results:

   ```powershell
   git add backend/eval/cache backend/eval/results
   git commit -m "Eval: <step> with <model tag>"
   git push
   ```

   On the laptop, pull and rerun the same step with `--replay-only`: it must reproduce the result
   with no model calls.

## Troubleshooting

- `ollama ps` shows a CPU share: the model does not fit in VRAM; close other GPU programs or pick a
  smaller model.
- Very slow answers: check `ollama ps`, and that `OLLAMA_NUM_PARALLEL` is 1.
- Connection refused on port 11434: start Ollama from the Start menu.
- Determinism: temperature 0 with a fixed seed usually repeats on one GPU, but not across drivers or
  cards. The paper reports measured repeat agreement and reproduces results from the cache.
