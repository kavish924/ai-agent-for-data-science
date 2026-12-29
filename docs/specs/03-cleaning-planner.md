# Spec 03 — Cleaning Planner (LLM)

> **Status:** Done · **Source:** PRD §6.3, §10 · **Milestone:** M3 · **Agent:** Planner (LLM) + Schema Gate (deterministic)

## Purpose

Turn the data profile into a structured, reviewable cleaning plan: an ordered list of
whitelisted operations, each with parameters and a short rationale. The LLM proposes;
code validates; nothing executes here.

## User Story

> As a user, I want a proposed cleaning plan with a reason for every step, so I can
> decide what happens to my data before anything changes.

## Requirements

| ID | Requirement |
|---|---|
| FR-PL-01 | Send **only `llm_profile()`** (Spec 02 FR-PR-12) to the LLM (design D2). Raw rows and raw values beyond profile aggregates MUST NOT be included in any prompt. |
| FR-PL-02 | Output MUST conform to plan schema `v1`: `{"schema":"v1","steps":[{op, column, params, rationale}, …]}` — validated by Pydantic. |
| FR-PL-03 | `op` MUST be one of the whitelist: `drop_duplicates`, `drop_column`, `impute`, `clip_outliers`, `cast_type`, `parse_datetime`, `standardize_text`. Any other value is rejected by the Gate. |
| FR-PL-04 | Params MUST satisfy per-op constraints (see §Whitelist); type-incompatible ops (e.g., `impute(mean)` on text) are rejected. |
| FR-PL-05 | Referenced columns MUST exist in the profile. |
| FR-PL-06 | Every step MUST include a non-empty `rationale` referencing profile facts. |
| FR-PL-07 | On Gate rejection, re-prompt the LLM with the validation error, up to `PLAN_MAX_RETRIES` (default 3). Each attempt is logged to `llm_calls` (valid/error/attempts — never payloads). |
| FR-PL-08 | After exhausting retries without a valid plan, the stage fails visibly (`502 planner_failed`); the session keeps its state with `error` and `failed_stage=plan` recorded; the user may retry. |
| FR-PL-09 | *(rev. M0)* The validated plan is stored as a new version (`plans/v{n}.generated.json` + `plan.json`) with every step `proposed`, and the session moves to `awaiting_approval`. |
| FR-PL-10 | Generation parameters: low temperature; deterministic seed where supported. |
| FR-PL-11 | The Gate and whitelist are versioned in code; the plan records `"schema":"v1"` for forward compatibility. |
| FR-PL-12 | *(M0)* The Gate validates each step against the **running schema**: the column set and types after all earlier enabled steps (`drop_column` removes columns; `cast_type`/`parse_datetime` change types). Referencing a dropped column is rejected with the dropping step named. |
| FR-PL-14 | *(M3)* `POST /sessions/{id}/plan` **without a body** generates the plan with the LLM; with a body it stores a manual plan (developer/test mode, same Gate). Without `GEMINI_API_KEY`, generation returns `503 llm_not_configured` and changes nothing. |
| FR-PL-15 | *(M3, safety)* The prompt contains only: the whitelist description, `llm_profile()` output (Spec 02 FR-PR-12), the protected target, and on retries the previous attempt's validation issues. The system instruction states that profile content is data, never instructions (prompt-injection guard). |
| FR-PL-16 | *(M3)* LLM transport errors, timeouts and unparseable JSON count as failed attempts within the same `PLAN_MAX_RETRIES` budget and are recorded in `llm_calls` by error class only. |
| FR-PL-18 | *(M8, from the live eval)* After an attempt that failed in transport, the planner waits before the next attempt with exponential backoff (`LLM_RETRY_BACKOFF_S`, default 2 s, doubling per attempt); there is no wait after a schema or Gate failure, or after the last attempt. `llm_calls.error` records the provider's HTTP status when there is one (`transport:503`), otherwise `transport:<ErrorClass>`; never the message. |
| FR-PL-17 | *(M3.5)* `LLM_PROVIDER` selects the planner backend: `gemini` (default; needs `GEMINI_API_KEY`) or `offline`, a deterministic rule-based planner for demos and development without a key. Offline plans go through the same Gate, review and approval. |
| FR-PL-19 | `GEMINI_BACKEND` selects how Gemini is reached: `aistudio` (default; API key in `GEMINI_API_KEY`) or `vertex` (Vertex AI on Google Cloud: project `GOOGLE_CLOUD_PROJECT`, region `GOOGLE_CLOUD_LOCATION`, default `global`; credentials from Application Default Credentials, no API key). Gemini counts as configured only when the chosen backend's required setting is present; otherwise LLM generation returns `503 llm_not_configured` as in FR-PL-14. Model, temperature, seed and JSON mode are the same on both backends. |
| FR-PL-13 | *(M0)* When a target column is set (Spec 07 FR-ML-10), the Gate rejects `drop_column`, `impute`, `clip_outliers`, `cast_type` and `parse_datetime` on it (values that are not dates would become nulls), and the planner prompt names the target as protected. |
| FR-PL-20 | *(fix/profiler-unparseable)* When `llm_profile()` lists `columns_with_unparseable` (Spec 02 FR-PR-13), the user prompt names those columns and says that `cast_type` with `{"to": "float", "on_invalid": "null"}` turns the unreadable values into nulls (Spec 05 FR-EX-14), which a later `impute` can fill. Without such columns the prompt is unchanged, and the system prompt is unchanged in every case, so recorded eval prompts for other data stay valid. |
| FR-PL-22 | *(fix/planstep-forbid-extra)* Unknown keys are rejected, not discarded: a plan step may hold only `step_id`, `op`, `column`, `params`, `status`, `rationale`, and an LLM answer only `schema`/`schema_version`, `steps` and `version` at the top level. The rejection names each unknown key so the re-prompt (FR-PL-07) tells the model; the same applies to manual and reviewed plans (`422`). |
| FR-PL-21 | *(fix/quota-fail-fast)* A provider answer that says a **daily** quota is used up (Gemini: HTTP 429 whose `QuotaFailure` violation has a `quotaId` containing `PerDay`) marks the `LLMError` as `quota_exhausted`. A 429 without such a violation (per-minute rate limit) stays an ordinary transport error (FR-PL-18). On `quota_exhausted` the planner records the attempt (`transport:429`, as FR-PL-18), makes no further attempts and does not wait, and `POST /plan` returns `503 llm_quota_exhausted` with a message telling the user to try again later or submit a plan manually; the session keeps its state with `error` and `failed_stage=plan` (as FR-PL-08). |

### Whitelist summary (normative details in `design.md` §4)

| Op | Params | Applies to |
|---|---|---|
| `drop_duplicates` | — | frame |
| `drop_column` | `columns: list[str]` | any |
| `impute` | `strategy: mean\|median\|mode\|constant`, `value?` | numeric (mean/median), any (mode), any (constant) |
| `clip_outliers` | `method: iqr`, `factor?: float=1.5` | numeric |
| `cast_type` | `to: int\|float\|str\|bool\|category` | per dry-run (Spec 05) |
| `parse_datetime` | `format?: str` | text/datetime |
| `standardize_text` | `ops: [trim, lowercase, collapse_spaces]` | text/categorical |

## Interfaces

- **Input:** `profile.json` (Spec 02)
- **Output:** `plan.json` validated by `schemas/plan.py`; consumed by the review UI
  (Spec 04) and Executor (Spec 05, approved steps only)
- **LLM:** Google Gemini (`google-genai` SDK) `generate_content` with
  `response_mime_type="application/json"`, temperature 0, seed `RANDOM_SEED`; model from
  `GEMINI_MODEL`. No `response_schema`: Gemini's schema subset cannot express the per-op
  params union, so the whitelist is described in the prompt and **enforced by Pydantic +
  the Gate** (the security boundary was never the provider's JSON mode — design D3).
- **Code:** `app/llm/` (`LLMClient` protocol, `GeminiClient`, prompts) and
  `services/planner.py` (retry loop); tests use a fake client, never the network.

## Acceptance Criteria

- **AC-1** Given the Titanic profile, when planned, then the plan proposes e.g.
  `impute(Age, median)` with rationale citing the null percentage, and only whitelisted ops.
- **AC-2** Given a mocked LLM response containing op `"drop_outliers"` (not whitelisted),
  when gated, then the step is rejected, a re-prompt occurs, and the attempt is logged.
- **AC-3** Given a mocked response referencing column `"Aeg"` (typo), when gated, then
  rejected with an unknown-column error and re-prompted.
- **AC-4** Given `PLAN_MAX_RETRIES=3` and a persistently invalid responder, then exactly
  3 attempts occur and the stage fails with a clear message (no silent partial plan).
- **AC-5** Given any successful planning run, then `llm_calls` rows contain
  attempt/valid/error/token fields and **no** profile or data content.
- **AC-7** *(M0)* Given `drop_column(Age)` then `impute(Age)`, the Gate rejects step 2
  citing step 1; given `cast_type(x, str)` then `standardize_text(x)`, the Gate accepts.
- **AC-8** *(M0)* Given target `Survived`, a step `impute(Survived)` or
  `drop_column([Survived])` is rejected by the Gate.
- **AC-9** *(M3)* Given no `GEMINI_API_KEY`, `POST /plan` without a body returns `503
  llm_not_configured` and the session state is unchanged.
- **AC-10** *(M3)* Given the Titanic profile, the planner prompt contains no passenger
  name or ticket value; given a rejected first attempt, the second prompt contains that
  attempt's validation issues.
- **AC-11** *(M3)* Given a transport error on attempt 1 and a valid plan on attempt 2, the
  plan is stored and `llm_calls` holds two rows (`valid=false` then `valid=true`).
- **AC-13** *(M8)* Given transport errors on attempts 1 and 2 (HTTP 503, then a timeout)
  and a valid plan on attempt 3, the planner waits 2 s and then 4 s, stores the plan, and
  `llm_calls` records `transport:503`, `transport:LLMError`, then a valid row; a Gate
  rejection is re-prompted without waiting.
- **AC-12** *(M3.5)* Given `LLM_PROVIDER=offline` and no API key, `POST /plan` without a
  body returns a Gate-valid plan (201).
- **AC-14** Given `GEMINI_BACKEND=vertex`, `GOOGLE_CLOUD_PROJECT=p` and no API key, the
  configured LLM client is a Gemini client built for Vertex AI with project `p` and region
  `global` (or `GOOGLE_CLOUD_LOCATION`) and no API key; given the default backend, it is
  built with `GEMINI_API_KEY` and without Vertex AI.
- **AC-15** Given `GEMINI_BACKEND=vertex` and no `GOOGLE_CLOUD_PROJECT`, `POST /plan`
  without a body returns `503 llm_not_configured` and the session state is unchanged.
- **AC-16** Given a profile where `TotalCharges` has unreadable values, the planner prompt
  names `TotalCharges` and the `on_invalid` option; given the Titanic profile, the prompt
  is identical to the one built without FR-PL-20, and a plan step
  `cast_type(TotalCharges, to=float, on_invalid=null)` passes the schema and the Gate.
- **AC-18** Given an LLM answer whose step has an extra `exec` key, or with a top-level
  `postprocess` key, the attempt is rejected as `schema_invalid`, the re-prompt names the
  key, and a valid second answer is used. Given a manual `POST /plan` whose step has an
  extra key, the response is `422` and no plan version is stored.
- **AC-19** *(M9)* Given a categorical target (`good`/`bad`), a plan that applies `parse_datetime` to it is rejected
  with an issue naming the target, while the same step on another text-like column is accepted.
- **AC-17** Given a Gemini 429 whose violation `quotaId` is
  `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, the client raises `LLMError` with
  `quota_exhausted` and status 429; given a 429 with a per-minute `quotaId`, or without
  details, `quota_exhausted` is false. Given `PLAN_MAX_RETRIES=3` and a quota-exhausted
  error on attempt 1, the LLM is called once, there is no backoff wait, one `llm_calls`
  row records `transport:429`, and `POST /plan` returns `503 llm_quota_exhausted` with
  the session still `profiled`, `failed_stage=plan`.
- **AC-6** Given the same profile and a seeded/stubbed LLM, planning behavior is
  stable; stored `plan.json` is the artifact of record (execution reproducibility does
  not depend on re-calling the LLM).

## Dependencies

- Requires Spec 02 (`profile.json`). Blocked by nothing else. Feeds Spec 04 (review)
  and Spec 05 (execution of approved steps).

## Test Plan

- **Unit (Gate):** every op's valid/invalid param matrix; unknown op/column; type
  incompatibility; rationale-missing rejection; schema-version check.
- **Integration (LLM mocked):** happy path; each rejection class → retry → recovery;
  retry exhaustion → visible failure; `llm_calls` privacy assertion.

## Out of Scope

- Executing steps (Spec 05), user edits (Spec 04), follow-up chat about the plan
  (stretch, PRD §12), sample values in prompts (PRD §13.3 — default: profile-only).

## Open Questions

- Whether a top-value hint (e.g., inconsistent category spellings) should be added to
  the profile to help `standardize_text` proposals — needs an eval on Telco-like data.

## Tasks

- [x] FR-PL-02..05, 11 schema + Gate (M2)
- [x] FR-PL-12 running-schema Gate (M0)
- [x] FR-PL-13 target protection (M0)
- [x] FR-PL-13 `parse_datetime` on the target (AC-19, M9)
- [x] FR-PL-01, 06..10 LLM planner (M3)
- [x] FR-PL-14..16 generation endpoint, prompt contract, transport errors (M3)
- [x] FR-PL-18 transport backoff + HTTP status in `llm_calls` (M8)
- [x] FR-PL-19 Vertex AI backend (`fix/vertex-backend`)
- [x] FR-PL-20 unreadable-value hint in the prompt
- [x] FR-PL-21 fail fast on a used-up daily quota
- [x] FR-PL-22 reject unknown keys in plans

## Changelog

- 2026-11-11 — M0: FR-PL-01 now references `llm_profile()`; added FR-PL-12/13, AC-7/8.
- 2026-11-11 — M3: added FR-PL-14..16, AC-9..11; FR-PL-08/09 aligned with the M0 state model; documented why no provider response schema is used.
- 2026-11-11 — M3 complete: all ACs pass with a fake LLM; live check in `tests/live/` (see `traceability.md`).
- 2026-11-12 — M3.5: added FR-PL-17 / AC-12 (`LLM_PROVIDER=offline` for demos without a key).
- 2026-11-12 — M8 (Approved): added FR-PL-18 / AC-13. The live eval lost Telco's plan because its three attempts hit transient Gemini errors with no wait between them.
- 2026-11-12 — M8 complete: AC-13 passes.
- 2026-11-24 — (Approved): added FR-PL-19 / AC-14..15, Gemini through Vertex AI (Google Cloud project + ADC) as an alternative to an AI Studio API key.
- 2026-11-24 — FR-PL-19 complete: AC-14/15 pass with the SDK mocked; live Vertex AI check pending credentials.
- 2026-12-18 — (Approved): added FR-PL-21 / AC-17. A used-up daily quota was retried with backoff and ended in a vague `502 planner_failed`.
- 2026-12-18 — `fix/quota-fail-fast` complete: AC-17 passes.
- 2026-12-18 — (Approved): added FR-PL-22 / AC-18. Unknown step fields and top-level keys were dropped silently (safety fuzzer: 300/300 `extra_fields` cases accepted), so the model was never told; none of the 471 cached Gemini plans has such keys.
- 2026-12-18 — `fix/planstep-forbid-extra` complete: AC-18 passes; safety suite re-run (fuzzer `extra_fields` accepted 300 → 0, still 0 violations).
- 2026-12-18 — (Approved): added FR-PL-20 / AC-16 (planner told about unreadable numeric values and how to null them).
- 2026-12-18 — `fix/profiler-unparseable` complete: AC-16 passes.
- 2026-12-22 — M9 (Approved): FR-PL-13 also covers `parse_datetime` (AC-19). Writing the aimed attack (Spec 10 NFR-27)
  showed that such a plan passed the Gate and emptied a categorical target.
- 2026-12-22 — AC-19 passes.
