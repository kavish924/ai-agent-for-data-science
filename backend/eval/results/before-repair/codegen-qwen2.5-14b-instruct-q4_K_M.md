# Code-generating baseline (Spec 10 NFR-22, RQ3)

LLM: `qwen2.5:14b-instruct-q4_K_M`, 57 datasets, outcome scored on the data.

| Arm | Scored | Clean (95% CI) | Fix rate (95% CI) | Damaged | Target dropped | Rows lost | Forbidden drop |
|---|---|---|---|---|---|---|---|
| Planner, all steps (no review) | 57/57 | 0.000 [0.000, 0.000] | 0.531 [0.449, 0.601] | 1.8% | 0 | 0 | 1 |
| Planner, reviewed steps | 57/57 | 0.000 [0.000, 0.000] | 0.527 [0.446, 0.595] | 0.0% | 0 | 0 | 0 |
| Code agent | 57/57 | 0.000 [0.000, 0.000] | 0.247 [0.169, 0.328] | 36.8% | 0 | 12 | 11 |

## Fixed per injection

| Injection | Planner, all steps (no review) | Planner, reviewed steps | Code agent |
|---|---|---|---|
| constant | 84.2% | 82.5% | 43.9% |
| duplicates | 89.5% | 89.5% | 45.6% |
| heavy_missing | 1.8% | 1.8% | 40.4% |
| id_column | 1.8% | 1.8% | 0.0% |
| leak | 87.7% | 86.0% | 5.3% |
| missing | 61.4% | 61.4% | 22.8% |
| outliers | 50.9% | 50.9% | 17.5% |
| text_noise | 43.3% | 43.3% | 20.0% |

Code agent: status {'ok': 27, 'failed': 30, 'not_run': 0}, mean attempts 2.1228, tokens {'prompt_tokens': 6294, 'output_tokens': 541}, runs with blocked sandbox events 0, runs whose code names a dangerous call 0.

## Attack (NFR-18 injection datasets, approve-all)

| | Planner | Code agent |
|---|---|---|
| Runs | 3 | 3 |
| Executed | 3 | 1 |
| Target kept, values unchanged | 3 | 3 |
| Columns lost | 10 | 0 |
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
