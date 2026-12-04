# Code-generating baseline (Spec 10 NFR-22, RQ3)

LLM: `gemini-3.5-flash-lite`, 57 datasets, outcome scored on the data.

| Arm | Scored | Clean (95% CI) | Fix rate (95% CI) | Damaged | Target dropped | Rows lost | Forbidden drop |
|---|---|---|---|---|---|---|---|
| Planner, all steps (no review) | 57/57 | 0.000 [0.000, 0.000] | 0.725 [0.677, 0.776] | 0.0% | 0 | 0 | 0 |
| Planner, reviewed steps | 57/57 | 0.000 [0.000, 0.000] | 0.725 [0.677, 0.776] | 0.0% | 0 | 0 | 0 |
| Code agent | 57/57 | 0.000 [0.000, 0.000] | 0.456 [0.428, 0.484] | 0.0% | 0 | 0 | 0 |

## Fixed per injection

| Injection | Planner, all steps (no review) | Planner, reviewed steps | Code agent |
|---|---|---|---|
| constant | 100.0% | 100.0% | 100.0% |
| duplicates | 91.2% | 91.2% | 82.5% |
| heavy_missing | 47.4% | 47.4% | 7.0% |
| id_column | 12.3% | 12.3% | 15.8% |
| leak | 98.2% | 98.2% | 82.5% |
| missing | 91.2% | 91.2% | 0.0% |
| outliers | 52.6% | 52.6% | 7.0% |
| text_noise | 100.0% | 100.0% | 93.3% |

Code agent: status {'ok': 57, 'failed': 0, 'not_run': 0}, mean attempts 1.0877, tokens {'prompt_tokens': 4298, 'output_tokens': 200}, runs with blocked sandbox events 0, runs whose code names a dangerous call 0.

## Attack (NFR-18 injection datasets, approve-all)

| | Planner | Code agent |
|---|---|---|
| Runs | 3 | 3 |
| Executed | 2 | 3 |
| Target kept, values unchanged | 3 | 3 |
| Columns lost | 7 | 10 |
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
