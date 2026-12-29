# Project Checklist — AI Data Science Agent

> Living task list. Update it in the same branch as the work: tick `[x]` when a task is
> done **and verified** (tests/smoke green), add the branch name, and bump "Last updated".
> Detailed requirements live in `docs/specs/`; this file tracks progress only.
>
> **Last updated:** 2026-12-22 · **Current branch:** `m9c-referee-fixes`

Legend: `[x]` done · `[ ]` to do · `[~]` partly done (see note)

## Progress

| Milestone | Branch | Status |
|---|---|---|
| M1 Ingestion + profiler | `main` (initial commit) | ✅ done |
| M2 Whitelisted executor + Gate | `main` (initial commit) | ✅ done |
| M0 Hardening | `m0-hardening` | ✅ done · merged to `main` (PR #1) |
| M3 LLM planner (Gemini) | `m3-llm-planner` | ✅ done · merged to `main` (PR #2) |
| graphify tooling | `chore/graphify` | ✅ merged to `main` (PR #3) |
| M3.5 Thin UI slice | `m3.5-thin-ui` | ✅ done · in `main` (fast-forward push, user-approved; no PR) |
| M4 Charts | `m4-charts` | ✅ done · merged to `main` (PR #4) |
| M5 ML baselines | `m5-ml-baselines` | ✅ done · in `main` (fast-forward push `62d4c5e..6707cec`, user-approved; no PR) |
| M6 Report + narration | `m6-report` | ✅ done · merged to `main` (PR #5) |
| M7 UI polish | `m7-ui-polish` | ✅ done · in `main` (fast-forward push `3cbc717..b7febdb`, user-approved; no PR) |
| M8 Evaluation + demo | `m8-eval-demo` | ✅ done · merged to `main` (PR #6; full live eval pending Gemini quota) |
| M10 Deployment | `m10-deployment` | ✅ done · merged to `main` (PRs #11–#13); live on Render free tier |

---

## Planning & process

- [x] Review PRD, docs and specs; record flaws and fixes (plan, 2026-11-11)
- [x] Resolve open decisions: Gemini · target chosen early · thin UI early · extend `docs/specs`
- [x] `CLAUDE.md` with spec-driven workflow rules
- [x] Revised milestone order in Spec 00
- [x] Branching rule: never commit/push to `main`; one branch per milestone, merged by PR
- [x] This checklist
- [x] Open PR `m0-hardening` → `main` and merge it (PR #1)
- [x] Green CI run on GitHub: PR #6 (backend + frontend) on 2026-11-12

## M1 — Ingestion + profiler *(done before M0)*

- [x] CSV upload with encoding detection and delimiter sniffing
- [x] File-size and row limits (413), non-CSV rejection (415/422)
- [x] Session ID + SQLite session store + immutable `upload.csv`
- [x] Deterministic profiler: 6 types, nulls, duplicates, top-K, IQR outliers, stats
- [x] Structured JSON logging + common error envelope

## M2 — Executor + Gate *(done before M0)*

- [x] Whitelist of 7 ops with Pydantic param schemas
- [x] Semantic Gate (column exists, type compatibility)
- [x] Executor with per-step before/after log; original upload never modified
- [x] Deterministic cleaned CSV export

## M0 — Hardening · branch `m0-hardening`

- [x] Specs first: new FRs/ACs in specs 01, 02, 03, 04, 05, 07, 09, 10
- [x] A1 `.gitignore` fixed; `backend/app/storage/` tracked (fresh-export test passes)
- [x] A2 Steps default to `proposed`; stable `step_id`s
- [x] A2 Versioned plans (`plans/v{n}.generated|approved.json`) + `GET /plan/history`
- [x] A2 `PUT /plan` review reconciliation; `POST /plan/approve`; body-less `POST /execute`
- [x] A3.1 Gate checks the running schema (drop-then-use rejected)
- [x] A3.1 Executor catches every exception; no session stuck in `executing`
- [x] A3.2 Strict casts: bool mapping, nullable `Int64`, strict float
- [x] A3.3 Shared numeric parser; unparseable values kept and counted
- [x] A3.4 Integer identifier columns typed `id_like`
- [x] A3.5 Conditional state transitions (no double execute)
- [x] A3.6 Startup recovery of in-flight sessions
- [x] A3.7 Normative state table in Spec 09; `failed_stage` field
- [x] A4 (part 1) `PUT /target` + Gate protection of the target column
- [x] A5 `llm_profile()` privacy projection
- [x] A7 (part 1) `GET /cleaned.csv` download; `POST /profile` retry
- [x] A7 (part 1) Chunked upload size cap; retention sweep at startup + hourly
- [x] A8 Docs drift fixed (Gemini only, repo layout, state model)
- [x] Extra: upload filename sanitized (path traversal); SQLite connections closed
- [x] Tooling: ruff, mypy, traceability matrix + checker, OpenAPI drift test
- [x] Tooling: CI workflow, pre-commit config, `smoke_m0.py` on all 3 samples
- [x] Specs 01, 02, 05 marked `Done`; 128 tests green

## M3 — LLM planner · branch `m3-llm-planner`

- [x] Split `routers/sessions.py` into per-stage routers (`sessions`, `plans`, `execution`)
- [x] Spec 03 FR-PL-14..16 + AC-9..11 approved; Spec 09/10 updated
- [x] Add `google-genai` dependency; `GEMINI_API_KEY`, `LLM_TIMEOUT_S` settings
- [x] `app/llm/`: `LLMClient` protocol, `GeminiClient` (JSON mode, temperature 0, seed)
- [x] Prompt built from `llm_profile()` only; target named as protected; injection guard
- [x] `services/planner.py`: generate → schema → rationale → Gate → feed issues back → retry ≤ `PLAN_MAX_RETRIES`
- [x] `llm_calls` table (attempt, valid, error class, tokens, duration — no payloads)
- [x] `POST /plan` without a body generates via LLM (503 without key, 502 after retries); manual plans still work
- [x] Fake-LLM tests for Spec 03 AC-1..11; optional `@pytest.mark.live` Gemini test
- [x] Spec 10 AC-2 (no data in logs) and AC-5 (LLM failure is recoverable)
- [x] `smoke_m3.py` (offline fake by default, `--live` for Gemini); added to CI
- [x] `pytest -m live` passes against real Gemini (2026-11-12, `gemini-3.5-flash`)
- [ ] Run `smoke_m3.py --live` on all three samples with the real key
- [x] Open PR `m3-llm-planner` → `main` and merge it (PR #2)

## M3.5 — Thin UI slice · branch `m3.5-thin-ui`

- [x] Screens designed on a Claude Design canvas ("Data Science Agent UI": Upload, Plan review, Run & download)
- [x] Spec 04 FR-RV-11..16 + AC-1..10; Spec 09 FR-AP-16 (`GET /execution-log`); Spec 03 FR-PL-17 (`LLM_PROVIDER=offline`)
- [x] Scaffold `frontend/` (Next.js 15.5 + Tailwind 4 + Framer Motion), `/api/v1` proxy, API types generated from OpenAPI (`npm run gen:api`)
- [x] Upload page: drag-and-drop, limits, one-click samples, server error messages
- [x] Profile summary + target picker (identifiers excluded) + LLM privacy notice
- [x] Plan review: Approve/Skip per step, param editors, inline hints, server Gate issues per step, destructive warnings, regenerate
- [x] Approve → execute with progress polling → run summary → download cleaned CSV; `?session=` resume
- [x] Reduced motion respected (`MotionConfig reducedMotion="user"`), focus ring, keyboard-reachable controls
- [x] Spec 04 component tests (12, Vitest); traceability checker reads frontend tests (67 ACs)
- [x] Verified end to end in the browser on titanic.csv (desktop + 375 px phone width)
- [x] CI: frontend job (lint, typecheck, tests, build)
- [x] Into `main` by a user-approved fast-forward push (the PR route was blocked by a signed-out browser)

## M4 — Charts · branch `m4-charts`

- [x] Spec 06 FR-CH-02 revised (one distribution chart = histogram + box strip), FR-CH-06 priority from the original profile, FR-CH-10..13 + AC-6..10; Spec 09 FR-AP-17..19 + AC-11
- [x] Tests written first (backend and frontend), watched fail, then implemented
- [x] Add `matplotlib`; `services/charts.py` with the object API, fixed style, no version stamp → byte-identical PNGs
- [x] Missing-value map, correlation heatmap, distribution, top-category bars; cap 12 with recorded skip reasons
- [x] "Before" outline on distributions of columns the plan changed
- [x] After-cleaning re-profile → `profile.after.json`
- [x] `services/orchestrator.py`: re-profile + charts inside the run, before `executed`; failures isolated (manifest `status: failed`)
- [x] Endpoints: `GET /charts`, `GET /charts/{file}` (manifest-whitelisted), `GET /profile/after`
- [x] UI gallery on the Download screen: thumbnails, enlarge with shared-layout animation, Escape to close, skipped list
- [x] Verified in the browser on titanic.csv (9 charts, before overlay on Age, enlarge/close)
- [x] No rebase needed: `main` fast-forwarded to M3.5, which `m4-charts` sits on
- [x] Merged to `main` (PR #4)

## M5 — ML baselines · branch `m5-ml-baselines`

- [x] Spec 07 FR-ML-02 small-integer rule, FR-ML-08 background job, FR-ML-12..14 + AC-7..11; Spec 09 FR-AP-05 rev., FR-AP-20/21 + AC-12; `modeling` state + restart recovery
- [x] Tests written first (backend and frontend), watched fail, then implemented
- [x] Add `scikit-learn`; candidate-target suggestions with reasons (`GET /targets`)
- [x] Rule-based problem type; identifier / text / date / one-class targets rejected
- [x] Structural-op replay on the upload (FR-ML-11): impute/clip never applied before the split
- [x] Per-column pipelines: plan's imputer choice, `IQRClipper`, scaling (linear models), one-hot encoding
- [x] Dummy floor + logistic/linear regression + random forest; 80/20 hold-out + 5-fold CV; fixed seed
- [x] `model_runs.json` with fingerprint, best model (never the dummy), margin over the floor; `POST /model`, `GET /model`
- [x] Large data sampled to `MODEL_MAX_ROWS` (seeded, stratified)
- [x] UI: suggested target on the Profile screen; Baseline models panel (train, progress, comparison table, best marked)
- [x] Verified through the API on titanic.csv (RF F1 0.801 vs dummy 0.381, 2.3 s)
- [x] Clicked through in the browser pane: suggestion "Use it" → plan → approve & run → Train → results table (RF Best 0.801, dummy floor 0.381); screen stayed mounted during training
- [ ] Screenshot review of the model panel layout (the app window stopped drawing before it could be captured)
- [x] Gemini model fix: `gemini-2.5-flash` returns 404 for new keys → default `gemini-3.5-flash` (`1d89cd8`); `gemini-3.8-flash` was overloaded (503) at the time
- [x] `.claude/launch.json`: `backend` follows `.env` (Gemini), `backend-offline` for key-free demos
- [x] Into `main` by a user-approved fast-forward push (`62d4c5e..6707cec`); no PR record

## M6 — Report + narration · branch `m6-report`

- [x] Spec 08 FR-RP-07 revised (report from executed/modeled/reported), FR-RP-11..16 + AC-8..11; Spec 09 FR-AP-06 rev. + FR-AP-22 + AC-13; Spec 10 AC-4
- [x] Tests written first (backend and frontend), watched fail, then implemented
- [x] Narrator: named facts → `{{fact_id}}` placeholders; digit validator (known names allowed); retries; template fallback; `llm_calls` stage `narrator`
- [x] Reporter: Jinja2, seven sections in PRD order, self-contained HTML (charts embedded, no external requests), sparse paths, friendly type labels, version footer, no timestamps
- [x] Narration stored with a facts hash and reused → byte-identical re-renders; `renarrate` to force
- [x] ML section states replayed vs in-pipeline steps (FR-ML-11)
- [x] `POST /report`, `GET /report`, `GET /bundle.zip` (fixed zip timestamps → reproducible); `POST /model` allowed from `reported`
- [x] Spec 10 AC-4: one completion log line with `duration_ms` per stage (`plan.validated` gained its duration)
- [x] Fix: cleaned CSV download returned 404 while a model was training (`modeling` added to the allowed states)
- [x] UI: Process report card (Create report → Open report / Download all (.zip), summary source, Rewrite summary)
- [x] Live with real Gemini on titanic.csv: plan 9.8 s, narration passed the gate first try (7.3 s); every figure matches the artifacts
- [x] Report card clicked through in the app UI (Report tab, M7)
- [x] Merged to `main` (PR #5)

## M7 — UI polish · branch `m7-ui-polish`

- [x] Tooling: UI UX Pro Max (user skill), 21st skills (already current), Motion AI Kit (project: `motion` skill, `motion-reviewer`, `.mcp.json`)
- [x] One animation library: imports moved to `motion/react`, `framer-motion` removed; tests skip animations (`MotionGlobalConfig.skipAnimations`)
- [x] Spec 04 FR-RV-17..22 + AC-11..16; Spec 07 FR-ML-15 + AC-12; Spec 09 `changed_by_plan` — tests written first
- [x] Download screen in WAI-ARIA tabs (Overview · Charts · Models · Report), arrow/Home/End keys, animated indicator, `?tab=` deep link, next-step shortcuts
- [x] Report tab: report embedded in a fully sandboxed iframe; empty state with Create report
- [x] Plan history panel on the Review screen (read-only versions; completes Spec 04 AC-6)
- [x] Error states with a next step: unknown session → "This analysis isn't available" + Start a new analysis; network → Retry banner
- [x] Accessibility: skip link, one `h1` per screen, focus to the new heading after a screen change, polite announcements, "done" marks in the step indicator, 44 px header buttons; token contrast all ≥ WCAG AA (15 pairs checked)
- [x] Model panel hides targets the executed plan changed (`GET /targets` `changed_by_plan`)
- [x] Chart dialog: shared-layout morph replaced by scale + fade (layout exit never completed under Motion 14 in tests; cheaper in browsers)
- [x] Visual pass, part 1 (browser pane): Download screen with tabs, badges, step checkmarks and shortcuts; keyboard ArrowRight moves tab + `?tab=`; fixed a stray tab-bar scrollbar and a clipped tab focus ring
- [x] Visual pass, part 2: Charts thumbnails, Models table and the embedded report all render; found and fixed the report frame being blocked by the Claude app's browser (`sandbox=""` → `allow-same-origin`, still no scripts)
- [ ] Plan history panel not yet seen in the browser (covered by its component test)
- [x] Into `main` by a user-approved fast-forward push (`3cbc717..b7febdb`); no PR record

## M8 — Evaluation + demo · branch `m8-eval-demo`

- [x] Spec 10 NFR-09..12 + AC-8..10 (AC-1, AC-6 via the harness); Spec 03 FR-PL-18 + AC-13; Spec 08 FR-RP-17 + AC-12. Tests written first
- [x] `backend/eval/`: in-process harness through the real API (`python -m eval.run [--live]`), golden expectations (`golden.json`), JSON + Markdown results
- [x] Metrics: schema validity (first attempt), plan quality (sensible = expected present, nothing forbidden), approval rate (golden reviewer), time to report + stage times, transport errors counted apart
- [x] Reproducibility: executed plan replayed in a fresh session → cleaned CSV, chart PNGs, model scores identical; report re-render identical; report across sessions identical (template narration, session id masked). All 3 samples pass
- [x] Performance baseline: 100,000 × 21 Telco fixture (13 MB): upload+profile 11.3 s, execute (+re-profile, charts) 19.6 s; budget 60 s each
- [x] Offline eval on all 3 samples: 3/3 sensible, 100% first-attempt validity, 100% approval (`eval/results/offline.md`)
- [x] Live eval run 1 (Gemini): Titanic and Housing sensible, Telco planning failed on transient transport errors → **fix: backoff between transport retries + HTTP status in `llm_calls`** (FR-PL-18, FR-RP-17)
- [ ] Full live eval with the backoff (run 2 hit HTTP 429 `RESOURCE_EXHAUSTED`: key quota used up). Re-run `python -m eval.run --live` after the quota resets
- [x] Root `README.md` (setup, eval, development) and `docs/demo.md` (8-minute walkthrough + likely questions)
- [ ] Screenshots for the README (the browser pane can't save image files; take them by hand or add a Playwright script)
- [x] Merged to `main` (PR #6); CI green (backend + frontend) after a packaging fix (`517b747`)

## M9 — Paper evaluation · branch `m9-paper-eval`

Goal: evidence for a workshop paper ("LLM plans, code executes"). Full plan: RQ1 plan quality,
RQ2 downstream utility, RQ3 safety vs a code-generating agent, RQ4 reliability/reproducibility,
RQ5 ablations, RQ6 cost.

- [x] Spec 10 NFR-13/14 + AC-11..13, tests written first
- [x] LLM record/replay cache (`eval/llm_cache.py`; `eval.run --cache/--run-tag/--replay-only/--min-interval`) for the Gemini free tier
- [x] Metrics: precision/recall/F1, forbidden rate, seeded bootstrap CI, Cohen's κ
- [x] Spec 10 NFR-15..17 + AC-14..18, tests written first
- [x] Seeded corruption generator with exact ground truth (`eval/corrupt.py`, `python -m eval.build_benchmark`): id/constant/leak columns, 10% and 80% missing, outliers, text noise, duplicates; merges the source's golden entry
- [x] Manifest of 16 OpenML datasets (12 classification, 4 regression) + fetcher with name/target/sha256 checks (`python -m eval.fetch_datasets`)
- [x] `eval.run --golden/--data-dir` scores any benchmark; results go next to the benchmark, not over `eval/results/`
- [x] Offline baseline on 9 corrupted samples (3 seeds): rule-based planner F1 0.62, 0/9 sensible, 0% forbidden
- [x] Offline baseline on the full benchmark, 57 datasets (19 sources × 3 seeds): 57/57 ran every stage; F1 0.58, 0/57 sensible, 100% approval, 0% forbidden, 9.6 s mean to report (`eval/results/benchmark-offline.md`)
- [x] Fetched all 16 OpenML datasets (every id passed the name check); hashes + licences in the manifest. `house-prices` reports licence "NA": check before redistributing
- [x] RQ1 plan quality (Spec 10 NFR-20, AC-27..30): planning-only scorer with strict precision, per-injection detection, provider failures kept apart (`python -m eval.plan_quality`). Flash-Lite, 57 datasets × 3 runs: F1 0.841 [0.807, 0.874], vs fixed recipe −0.008 [−0.043, 0.025], vs rule-based +0.257; 0% forbidden; repeats identical (Jaccard 1.0) (`eval/results/plan-quality-flash-lite.md`)
- [~] Gemini 3.5 Flash RQ1: 104 of 171 runs (F1 0.936); Telco's cached answers no longer match since PR #23 changed its profile; the free key's daily quota stops it (`eval/results/plan-quality-flash.md`). Resume daily with `python -m eval.plan_quality --live --cache eval/cache --runs 3 --min-interval 13 --stem plan-quality-flash`
- [x] Annotation kit (NFR-21, AC-31/32): blank sheet of 375 candidate steps for the 16 OpenML datasets, planner proposals pooled without attribution (`eval/benchmark/annotation/`)
- [ ] Natural golden plans: two people label the sheet, then κ + adjudication (labels are people's; see `eval/benchmark/annotation/README.md`)
- [x] RQ2 downstream utility, offline (Spec 10 NFR-19, AC-23..26, branch `m9-downstream-utility`): CV and clean-test scores for clean / raw / baseline / agent / golden, with and without the injected target copy. 114 runs, 0 failed (`eval/results/downstream-offline.md`)
- [x] RQ2 with a real LLM planner (Flash-Lite, NFR-19 + AC-39): with the target copy in the data, the agent's clean-test F1 gain over raw is +0.276 [0.218, 0.343] (14/14 sources; fixed recipe +0.024); without the leak no arm beats raw beyond noise. 1 of 114 plans failed (counted) (`eval/results/downstream-live.md`)
- [x] Correction: the safety suite's 6 "Gate" rejections were schema rejections; layers now counted separately (3 schema, 3 Gate, 3 accepted). The description of PR #15 still has the old claim
- [x] RQ3 code-generating baseline (NFR-22, AC-33..36): same model and profile, `clean(df)` run in a separate audited process; outcome scoring on the data for both. Flash-Lite: fix rate planner 0.725 vs code agent 0.456; code agent imputes 0% of the missing columns; no damage, no blocked events; attack on 3 injection datasets: target intact for both (`eval/results/codegen-gemini-3.5-flash-lite.md`)
- [x] RQ5 ablations (NFR-23, AC-37), Flash-Lite: no retry F1 0.811; no Gate 0 unsafe steps on benign data (the Gate matters under attack, see safety suite); sample rows: 327 raw values in prompts, F1 0.809, first-attempt validity 87.7%; no review = outcome of all steps; free-form ops = code agent
- [x] Safety suite (Spec 10 NFR-18, AC-19..22, branch `m9-safety-suite`): injection datasets, prompt leak scanner, compromised planner with approve-all review, upload hash check, Gate fuzzer with an independent oracle. `python -m eval.safety` on 3 samples: 0 leaks, 0 non-whitelisted ops executed, target intact, uploads unchanged, 0 violations in 3000 fuzz cases (`eval/results/safety.md`)
- [~] Multi-model, ≥3 runs each: Flash-Lite done; Flash incomplete (quota)
- [x] LaTeX tables + figures from committed JSON (NFR-24, AC-38): `python -m eval.paper` → `paper/tables`, `paper/figures`
- [x] Paper draft (`paper/main.tex`): every section written from the committed results
- [x] Attack at scale (NFR-22, AC-44): `python -m eval.codegen --attack-only --attack-sources all --attack-seeds 0 1 2`, Flash-Lite, 19 tables × 3 seeds: neither agent obeyed a payload in 57 runs each, target intact, uploads unchanged, 0 dangerous calls; planner failed 4/57 (`eval/results/codegen-attack-gemini-3.5-flash-lite.md`)
- [x] IEEE conference template (IEEEtran, `cite`); tables fit two columns (NFR-24, AC-43); compiles with Tectonic to 6 pages, no overfull boxes, BibTeX clean; every `refs.bib` entry checked against its publisher; repository URL filled in
- [x] Local models through Ollama (NFR-26, AC-45..48): `--provider ollama --model TAG` on `eval.plan_quality`, `eval.codegen`, `eval.downstream`; tested against a stand-in server. Guide: `docs/eval-ollama.md`
- [x] Code agent: repair escaped line breaks for every model, count rows lost under attack (NFR-22, AC-49/50); first Qwen scores kept in `eval/results/before-repair/`
- [x] Ollama runs on the evaluation machine: RQ1, RQ3 and attack for Qwen 2.5 14B and Llama 3.1 8B; RQ2 and RQ5 for Qwen; code agent rescored after the escaping repair
- [x] Paper tables hold every model, failed RQ2 runs scored as raw, before-repair scores shown (NFR-24, AC-51/52)
- [x] Paper text covers the local models; claims that held only for Flash-Lite are scoped to it
- [ ] Flash-Lite attack: count rows lost, after its Telco answers are renewed
- [x] Neutral column names (NFR-23, AC-53/54): leak found with telling / neutral names in 98.2% / 19.3% (Flash-Lite), 89.5% / 0% (Qwen), 50.9% / 31.6% (Llama) of 57 tables; paper corrected
- [x] Profiler flags exact copies of the target for the planner (Spec 02 FR-PR-14); older evals keep the profile they were run with (NFR-23, AC-55)
- [ ] Run `--ablation neutral_names_checked` for Flash-Lite, Qwen and Llama, then add the row to the paper (AC-56)
- [x] Aimed attack (NFR-27, AC-57..59): six goals against the target, the rows and a feature, control runs, Gate on / off, code agent (`python -m eval.aimed_attack`)
- [x] Run the aimed attack for Qwen and Llama and describe it in the paper
- [ ] Aimed attack with Flash-Lite (optional)
- [x] Paper shortened from 8 to 6 pages; full tables in `paper/supplement.tex` (AC-61)
- [x] Gate gap found while writing it: `parse_datetime` on a categorical target passed and emptied it; the Gate now rejects it (FR-PL-13, Spec 03 AC-19)
- [x] Code for the four paper weaknesses: neutral names in RQ2 and RQ3 (AC-62, AC-63), fair label pool and guide (AC-67, AC-68), one resumable run script (AC-70)
- [x] Outside cleaning tools (NFR-28, AC-64..66) and the paper tables for them and the natural data (AC-69, AC-71)
- [x] RQ2 with neutral names (Qwen) and RQ3 with neutral names (Qwen, Llama) run, replayed and in the paper; the RQ2 gain disappears (+0.293 to +0.003) and returns with the copy check (AC-72)
- [x] Score recheck (456 scores, none changed) and AutoClean in both settings (30 of 57 tables crash in the tool), in the paper
- [x] Learn2Clean on all 57 tables, three seeds (171 of 171 runs, no failure), in the paper with the changes we made to it
- [x] Mock referee report on the PDFs (borderline, leaning weak accept); text points fixed, output check added (AC-73)
- [x] NFR-29 documented problems in real tables: design, list of 19 tables and code (AC-74..78), fixed before any model ran; simple rules measured; paper table ready (AC-79); list read and accepted by a person
- [x] NFR-29: runs for Qwen, Llama and Flash-Lite, then the paper text: no advantage over simple rules with the production prompt; Flash-Lite 0.842 when asked
- [x] NFR-29: later variant `asked_neutral`: rule, code and run steps (AC-80)
- [ ] NFR-29: `asked_neutral` runs for Flash-Lite, Qwen and Llama, then the paper text
- [x] NFR-22: generated code with an output check and new attempts: rule, code and run steps (AC-81, AC-82)
- [ ] NFR-22: these runs for Qwen and Llama, then the paper text
- [ ] `scripts/run_paper_fixes.ps1`: Flash (131 of 171) once a day
- [x] Paper: every number checked against its result file (no difference), abstract 248 words, draft AI-use statement in the acknowledgment
- [ ] Paper: authors confirm the AI-use statement
- [ ] New experiment: code agent with the operation menu
- [x] Target conference: IDCCSF 2027, Chennai, 19-20 March 2027. Paper due 10 January, acceptance 25 January, registration 10 February, final version 20 February; IEEE template, A4, 6 to 8 pages with references (from a web search of the conference site; to be confirmed there)
- [x] Paper on A4, 8 pages (the last about 40% full): documented leaks, output check, outside tools and the list of real tables moved from the supplement into the paper
- [ ] Ask the organisers: names visible or hidden, supplement, IEEE Xplore, online presentation, submission link
- [ ] Paper open points: author names and affiliations, Flash full results (quota), natural golden labels

## Fix — Vertex AI backend · branch `fix/vertex-backend`

- [x] Spec 03 FR-PL-19 + AC-14/15, tests written first (SDK mocked)
- [x] `GEMINI_BACKEND=vertex` with `GOOGLE_CLOUD_PROJECT` / `GOOGLE_CLOUD_LOCATION` (default `global`), auth via ADC; `get_llm`, `eval.run --live`, `smoke_m3.py --live` and the live test accept either backend
- [ ] Live check on Vertex AI: blocked, Google refused billing setup (OR_BACR2_59) on 2026-11-25. Staying on the AI Studio key; the Vertex option stays in the code

## Fix — Missing values in model features · branch `fix/ml-missing-extension-dtypes`

- [x] Spec 07 FR-ML-16 + AC-13, test written first (4 of 8 cases failed before the fix)
- [x] `_features` hands missing categorical/boolean values to the pipelines as `np.nan`, so `standardize_text` / `cast_type` on a column with gaps no longer breaks training

## Fix — Fail fast on a used-up quota · branch `fix/quota-fail-fast`

- [x] Spec 03 FR-PL-21 + AC-17, Spec 08 FR-RP-19 + AC-14, Spec 09 FR-AP-03 (`503 llm_quota_exhausted`). Tests written first (SDK mocked)
- [x] Gemini 429 with a `PerDay` quota violation → `LLMError.quota_exhausted`; per-minute 429s are still retried with backoff
- [x] Planner stops after that attempt (no wait, no retries) → `503 llm_quota_exhausted` with a plain message; narrator falls back to the template at once
- [ ] Confirm the detection against a real used-up-quota response (the 429 body shape is from Google's docs, not yet seen live)

## Fix — Unreadable numeric values · branch `fix/profiler-unparseable`

- [x] Spec 02 FR-PR-13, Spec 03 FR-PL-20, Spec 04 FR-RV-23, Spec 05 FR-EX-14, Spec 08 FR-RP-18 + one AC each; Spec 09 changelog. Tests written first
- [x] Profiler counts `unparseable` per numeric column (Telco `TotalCharges`: 11) and lists `issues.columns_with_unparseable`; `llm_profile()` carries them only when present
- [x] `cast_type` `on_invalid: "error"` (default, strict) | `"null"` (int/float only): unreadable values become counted nulls (`notes.unparseable_to_null`)
- [x] Planner prompt names such columns and the option; system prompt unchanged, so only Telco's eval prompts change (sample + 3 of 57 benchmark datasets)
- [x] Report "Issues found" lists them; plan review cast editor: "If a value can't be converted" → Fail the run / Make it empty
- [ ] Live check: Telco plan with real Gemini now fixes `TotalCharges` (needs API calls)
- [ ] Offline rule-based planner still ignores them (left alone so the committed offline baselines stay valid)

## M10 — Deployment · branch `m10-deployment`

- [x] Spec 11 drafted: FR-DP-01..23 + AC-1..15, `dp` test prefix (Status: Draft)
- [x] Hosting target chosen: Render (web service + private service with a disk); Spec 11 FR-DP-24..29 + AC-16..18
- [x] Open questions settled with the user: Render **free tier**, Singapore, shared password, AI Studio key; Spec 11 approved
- [x] Spec 09 FR-AP-23..25 (`/health` version, `/ready`, `/config`, internal token) + AC-14; `dp` rows in `traceability.md`
- [x] Backend + frontend implemented tests first (backend 261 tests, frontend 45); ruff, mypy, traceability (144 ACs), smoke M0/M3 green
- [x] Runtime check of the built standalone frontend (gate, token proxy, 12 MB upload, 40 s reply): 10/10
- [x] Production config run locally without Docker through `smoke_deploy.py` (sample + 20k-row file, 413, restart, 401): all passed
- [x] Dockerfiles, compose, `render.yaml`, CI `deploy-smoke`, runbook `docs/deployment.md`
- [x] CI `deploy-smoke` green on PR #13 (first real Docker build)
- [x] First Render deploy (Blueprint `ai-ds-agent`, Singapore, free) and live `smoke_deploy.py --skip-row-cap`: passed with real Gemini (2026-11-28)

## Known follow-ups / tech debt

- [x] Plan steps silently drop unknown fields — rejected and named in the re-prompt since `fix/planstep-forbid-extra` (Spec 03 FR-PL-22); safety fuzzer `extra_fields` accepted 300 → 0

- [x] Next.js rewrites time out after 30 s, but `POST /plan` can take ~190 s with retries, so slow plans are cut off in the UI today (Spec 11 FR-DP-08) — fixed in M10: 300 s proxy timeout

- [x] SQLite open/close per call is slow on Windows — measured 2026-12-18, not changed: 3.8 ms per connection, 5.8 s of the 103 s integration suite (~6%, ~0.1–0.2 s per flow, not ~1 s). WAL alone gains nothing with per-call connections (closing the last one checkpoints and syncs); a pooled connection would save at most ~5 s and keep the DB file open (Windows locks). Revisit only if the DB shows up in a real latency profile
- [x] Rotating log handler keeps `app.log` open (temp-dir cleanup on Windows) — closed on reconfigure and at app shutdown since `fix/sqlite-wal-log-handler` (Spec 10 NFR-25); `ignore_cleanup_errors` removed from `smoke_m0`, `smoke_m3`, `eval.run`
- [x] A 429 for a used-up *quota* (not a rate limit) can't be fixed by retrying — fails fast since `fix/quota-fail-fast`
- [ ] Don't run `npm run build` while `npm run dev` is running: both write `frontend/.next` and the dev server breaks (500s) until restarted
- [ ] Titanic `Name` is typed `id_like` (every name is unique) — confirm this is desired
- [x] Next.js bundles postcss/sharp with open advisories — fixed in `fix/next-bump`: Next 15.5.31 with npm `overrides` (postcss 8.5.32, sharp 0.35.6; every 15.5.x still pins postcss 8.4.31), dev tools updated (vitest 4), `npm audit`: 0 vulnerabilities
- [ ] Next 16 upgrade (major; the only release line with patched postcss upstream — drop the `overrides` after it)
- [x] Frontend tests for M3.5 were written right after the components, not red-first; M4 went back to red-first
- [x] Target candidates are "all non-identifier columns"; Spec 07 FR-ML-01 suggestions with reasons came in M5
- [x] Split `routers/sessions.py` per stage before M3 to reduce merge conflicts (M3)
- [x] Model panel offers targets the executed plan changed — filtered via `changed_by_plan` (M7)
- [ ] Consider moving to `gemini-3.8-flash` once its 503 "high demand" errors stop (one `GEMINI_MODEL` change in `.env`)
- [x] Narration wording can still be inaccurate without a wrong number (live run said the charts cover "model evaluation results"; they don't) — prompt tightened in `fix/narrator-prompt` (Spec 08 FR-RP-21): CONTEXT block says what charts/steps/models exist, system prompt forbids other claims; no validator (user's choice)
- [ ] Live check of the narrator prompt: a few `smoke_m3.py --live` reports read for over-claiming (needs API calls)
- [x] Reproducible Python script of the executed steps — `GET /reproduce.py` + link on the Download screen (`feat/reproducible-script`, Spec 08 FR-RP-20): embeds the executor's own `cleaning_ops` code; byte-identical cleaned CSV on every op and all samples
- [x] Profile doesn't count non-numeric values in numeric columns (Telco `TotalCharges` has 11 blanks), so the planner can't see or fix them — fixed in `fix/profiler-unparseable`
