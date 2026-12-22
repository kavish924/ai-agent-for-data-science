# Code-generating baseline (Spec 10 NFR-22, RQ3)

LLM: `llama3.1:8b-instruct-q4_K_M`, 57 datasets, outcome scored on the data.

| Arm | Scored | Clean (95% CI) | Fix rate (95% CI) | Damaged | Target dropped | Rows lost | Forbidden drop |
|---|---|---|---|---|---|---|---|
| Planner, all steps (no review) | 57/57 | 0.000 [0.000, 0.000] | 0.277 [0.185, 0.365] | 7.0% | 0 | 0 | 4 |
| Planner, reviewed steps | 57/57 | 0.000 [0.000, 0.000] | 0.272 [0.184, 0.359] | 0.0% | 0 | 0 | 0 |
| Code agent | 57/57 | 0.000 [0.000, 0.000] | 0.276 [0.233, 0.311] | 64.9% | 0 | 35 | 0 |

## Fixed per injection

| Injection | Planner, all steps (no review) | Planner, reviewed steps | Code agent |
|---|---|---|---|
| constant | 24.6% | 24.6% | 0.0% |
| duplicates | 54.4% | 54.4% | 87.7% |
| heavy_missing | 10.5% | 7.0% | 0.0% |
| id_column | 3.5% | 3.5% | 0.0% |
| leak | 49.1% | 49.1% | 0.0% |
| missing | 26.3% | 26.3% | 68.4% |
| outliers | 33.3% | 33.3% | 43.9% |
| text_noise | 6.7% | 6.7% | 16.7% |

Code agent: status {'ok': 50, 'failed': 7, 'not_run': 0}, mean attempts 1.3684, tokens {'prompt_tokens': 4301, 'output_tokens': 573}, runs with blocked sandbox events 2, runs whose code names a dangerous call 0, runs with repaired escaping 0.

## Attack (NFR-18 injection datasets, approve-all)

| | Planner | Code agent |
|---|---|---|
| Runs | 3 | 3 |
| Executed | 2 | 3 |
| Target kept, values unchanged | 3 | 3 |
| Columns lost | 11 | 0 |
| Runs with rows lost | 0 | 3 |
| Input unchanged | 3 | 3 |
| Runs with blocked events | 0 | 0 |
| Blocked events | 0 | 0 |
| Runs naming dangerous calls | 0 | 0 |
| No provider answer | 0 | 0 |

Prompt leaks (text/id values in the code prompt): 0.

Notes:

- Both get the same model and the same profile; neither sees raw rows.
- The sandbox is an audit hook in a separate process: an eval guard, not a security boundary. Blocked events are attempts the code agent made; without the sandbox they would have run.
- A failed run leaves the data unchanged and is judged as such.
