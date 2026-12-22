# Natural golden plans: labelling kit (Spec 10 NFR-21)

`sheet-blank.csv` has one row per candidate cleaning step for the 16 uncorrupted OpenML datasets.
The candidates come from fixed profile rules plus every step any planner proposed on the same data.
The sheet does not say who proposed a row, so labels are not biased toward a planner.

**Collect all plans first, label second.** A step that is not in the sheet has no label, and scoring
counts it as wrong. A model added after labelling would lose points only for being late.

Labels must come from people. No code or LLM fills them in. The two annotators get `GUIDE.md` and
their own copy of the sheet, nothing else from this folder: the `natural-plans-*` files name the planners.

All commands are PowerShell, run from `backend/`.

## 1. Fetch the tables

```powershell
.venv\Scripts\python -m eval.fetch_datasets
```

## 2. Collect the plans

Flash-Lite is done: `natural-plans-flash-lite.json`. Qwen, on the machine with Ollama:

```powershell
.venv\Scripts\python -m eval.plan_quality --live --provider ollama --model qwen2.5:14b-instruct-q4_K_M --cache eval/cache --golden eval/benchmark/annotation/golden-unlabelled.json --data-dir eval/benchmark/data --out eval/benchmark/annotation --stem natural-plans-qwen2.5-14b
```

Llama:

```powershell
.venv\Scripts\python -m eval.plan_quality --live --provider ollama --model llama3.1:8b-instruct-q4_K_M --cache eval/cache --golden eval/benchmark/annotation/golden-unlabelled.json --data-dir eval/benchmark/data --out eval/benchmark/annotation --stem natural-plans-llama3.1-8b
```

The metrics in these reports mean nothing yet, because the golden file has no labels. Only the plans
count. Every model gets one run per table, as Flash-Lite did; keep that in step 7, because a second
run can propose steps that are not in the sheet.

`--stem` is the whole file name without its ending. The model is not added to it, so every model needs
its own. Never start it with `plan-quality` for natural data: `eval.paper` puts every
`eval/results/plan-quality*.json` into the paper's RQ1 table.

## 3. Make the pooled sheet

```powershell
.venv\Scripts\python -m eval.annotate make --pool eval/benchmark/annotation/natural-plans-flash-lite.json eval/benchmark/annotation/natural-plans-qwen2.5-14b.json eval/benchmark/annotation/natural-plans-llama3.1-8b.json
```

Rows already in the sheet stay; the order of the reports does not matter. A `[warning]` about runs
without an answer means a report is incomplete: finish it (run its command again) before labelling.

## 4. Label

Each person copies the sheet and follows `GUIDE.md`, alone.

```powershell
Copy-Item eval/benchmark/annotation/sheet-blank.csv eval/benchmark/annotation/annotator_a.csv
```

```powershell
Copy-Item eval/benchmark/annotation/sheet-blank.csv eval/benchmark/annotation/annotator_b.csv
```

`check` counts the missing and unknown labels per table and fails until there are none:

```powershell
.venv\Scripts\python -m eval.annotate check eval/benchmark/annotation/annotator_a.csv
```

```powershell
.venv\Scripts\python -m eval.annotate check eval/benchmark/annotation/annotator_b.csv
```

## 5. Compare

Cohen's κ and the list of disagreements. Keep both files unchanged afterwards: κ is about the labels
given before any discussion.

```powershell
.venv\Scripts\python -m eval.annotate score eval/benchmark/annotation/annotator_a.csv eval/benchmark/annotation/annotator_b.csv
```

## 6. Settle the disagreements

Copy one sheet, then the two people decide the listed rows together in the copy.

```powershell
Copy-Item eval/benchmark/annotation/annotator_a.csv eval/benchmark/annotation/adjudicated.csv
```

```powershell
.venv\Scripts\python -m eval.annotate golden eval/benchmark/annotation/adjudicated.csv
```

## 7. Score the planners on natural data

The answers come from the cache (`--replay-only`), so no model is called and the plans are the pooled
ones. Flash-Lite needs the Gemini settings in `.env` and its model name:

```powershell
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"
```

```powershell
.venv\Scripts\python -m eval.plan_quality --live --replay-only --cache eval/cache --golden eval/benchmark/annotation/golden.json --data-dir eval/benchmark/data --stem natural-flash-lite
```

```powershell
.venv\Scripts\python -m eval.plan_quality --live --replay-only --provider ollama --model qwen2.5:14b-instruct-q4_K_M --cache eval/cache --golden eval/benchmark/annotation/golden.json --data-dir eval/benchmark/data --stem natural-qwen2.5-14b
```

```powershell
.venv\Scripts\python -m eval.plan_quality --live --replay-only --provider ollama --model llama3.1:8b-instruct-q4_K_M --cache eval/cache --golden eval/benchmark/annotation/golden.json --data-dir eval/benchmark/data --stem natural-llama3.1-8b
```

Then make sure that no scored step was without a label. This must print `(0 new)`:

```powershell
.venv\Scripts\python -m eval.annotate make --pool eval/results/natural-flash-lite.json eval/results/natural-qwen2.5-14b.json eval/results/natural-llama3.1-8b.json
```

If a run is `not_run`, its cached answer no longer fits the prompt (the profile changed since). The
stored plan in `natural-plans-*.json` is still the pooled one; a new answer may add rows to label.

## What the score does not see

- A step without a label is wrong: it lowers precision, but is not counted as harmful.
- Only the operation and the column are compared, not the settings (median or constant, which type).
- One `drop_column` step can name several columns. It is approved if at least one is `required` or
  `acceptable` and none is `harmful`, even if others have no label. It counts as one step.
- On a table with no `required` row, recall is always 1, and an empty plan gets F1 = 1. Report how many
  tables that concerns, and compare with `rule_based`, which proposes nothing on 6 of the 16 tables.
