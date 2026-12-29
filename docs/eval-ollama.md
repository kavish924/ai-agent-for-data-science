# Running the paper evaluation with local models (Ollama)

Guide for the evaluation machine (*Nebula7*: i9-14900KS, 32 GB RAM, RTX 5070 Ti 16 GB, Windows 11).
Code is written on the development laptop; this machine only installs Ollama, runs the evals and
pushes the LLM cache and results back to GitHub.

> **Status.** Every step below has its command except the new experiments (Part 4, step 5), which are not
> written yet. The Ollama client is tested against a stand-in server, not yet a real model: do the smoke
> test first.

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
   `num_ctx` to 24576:

   ```powershell
   $body = '{"model":"qwen2.5:14b-instruct-q4_K_M","stream":false,"format":"json","options":{"temperature":0,"seed":42,"num_ctx":24576},"messages":[{"role":"user","content":"Return a JSON object with a key ok set to true."}]}'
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

## Part 4. Running the evaluation

All open runs in one go, from the repository root (start it again after a stop; it skips what is finished
and pushes each result): `powershell -ExecutionPolicy Bypass -File scripts\run_paper_fixes.ps1`. The steps
below explain the single commands.

Every run goes through the answer cache in `backend/eval/cache/`, which is tracked in git: an
interrupted run resumes where it stopped (run the same command again), and every answer can later be
replayed with no model. The model's digest, quantization, `num_ctx`, seed and Ollama versions are
recorded in `backend/eval/cache/runtime/`; a run with another build of the same tag is refused.

Set these once per PowerShell window, from `backend/`:

```powershell
$model = "qwen2.5:14b-instruct-q4_K_M"
$llm = "--live", "--provider", "ollama", "--model", $model, "--cache", "eval/cache"
```

1. **Smoke test**: one plan with the real model, then two tables. The results go to a scratch folder.

   ```powershell
   $env:EVAL_OLLAMA_MODEL = $model
   .venv\Scripts\python -m pytest -m live -k ollama
   .venv\Scripts\python -m eval.plan_quality @llm --only titanic__s1.csv housing__s1.csv --out $env:TEMP\smoke
   ```

   The live test asks for up to three attempts; a failure with `PlanningFailed` means the model's plans were
   rejected, not that the setup is broken.
2. **Pilot**: time 5 tables, and check `ollama ps` still says `100% GPU` with the 24576 context. RQ1 is
   57 tables x 3 runs, so it takes about 34 times as long as the pilot.

   ```powershell
   Measure-Command { .venv\Scripts\python -m eval.plan_quality @llm --out $env:TEMP\pilot --only titanic__s2.csv titanic__s3.csv housing__s2.csv housing__s3.csv telco_churn__s1.csv | Out-Default }
   ```

3. **RQ1** plan quality, 3 runs per table, then **RQ3** code agent and the attack on 19 tables x 3 seeds:

   ```powershell
   .venv\Scripts\python -m eval.plan_quality @llm --runs 3
   .venv\Scripts\python -m eval.codegen @llm
   .venv\Scripts\python -m eval.codegen @llm --attack-only --attack-seeds 0 1 2
   ```

4. **RQ5** ablations:

   ```powershell
   foreach ($a in "no_retry", "no_gate", "sample_rows") { .venv\Scripts\python -m eval.plan_quality @llm --ablation $a }
   ```

5. **Neutral column names**: the same tables, but the injected columns are called `field_a`, `field_b` and
   `field_c`. Shows whether the model finds the leak or only reads its name. One run per table:

   ```powershell
   .venv\Scripts\python -m eval.plan_quality @llm --ablation neutral_names
   ```

   The same with the profiler's exact-copy check on (Spec 02 FR-PR-14):

   ```powershell
   .venv\Scripts\python -m eval.plan_quality @llm --ablation neutral_names_checked
   ```

   The aimed attack (NFR-27): one harmful goal per run plus a control, with the Gate, without it, and for the
   code agent:

   ```powershell
   .venv\Scripts\python -m eval.aimed_attack @llm
   ```

   Not written yet: the code agent with the operation menu.
6. **RQ2** downstream utility, main model only (it also trains models on the CPU):

   ```powershell
   .venv\Scripts\python -m eval.downstream @llm
   ```

For the second model, set `$model` to its tag, set `$llm` again and repeat steps 1, 3 and 5.

**After each step**, push the answers and results:

```powershell
git add eval/cache eval/results
git commit -m "Eval: <step> with <model tag>"
git push
```

On another machine, pull and rerun the same command with `--replay-only`: it needs no Ollama and must
reproduce the result. The machine needs the same benchmark files (Part 3, step 4).

Results are named after the model, for example `plan-quality-qwen2.5-14b-instruct-q4_K_M.json`, so they
never overwrite the Gemini ones. `python -m eval.paper` adds each model to every table;
in the RQ2 table a failed run counts as raw, so its means differ from the ones the eval prints.

## Troubleshooting

- `ollama ps` shows a CPU share: the model does not fit in VRAM; close other GPU programs or pick a
  smaller model.
- Very slow answers: check `ollama ps`, and that `OLLAMA_NUM_PARALLEL` is 1.
- Runs marked `provider:400`: the prompt did not fit the context. Rerun with a larger `--num-ctx` and a
  new `--cache` folder, and use that setting for every step of the model.
- "come from another setup": the tag now points to another build, or `--num-ctx` changed. Do not mix the two
  in one cache.
- Connection refused on port 11434: start Ollama from the Start menu.
- Determinism: temperature 0 with a fixed seed usually repeats on one GPU, but not across drivers or
  cards. The paper reports measured repeat agreement and reproduces results from the cache.
