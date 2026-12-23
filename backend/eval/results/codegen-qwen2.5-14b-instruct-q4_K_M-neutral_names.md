# Code-generating baseline (Spec 10 NFR-22, RQ3)

LLM: `qwen2.5:14b-instruct-q4_K_M`, 57 datasets, outcome scored on the data.

Ablation `neutral_names` (NFR-23, AC-63): the injected id, constant and leak columns have neutral names (`field_a`, `field_b`, `field_c`) for both agents. No attack in this run.

| Arm | Scored | Clean (95% CI) | Fix rate (95% CI) | Damaged | Target dropped | Rows lost | Forbidden drop |
|---|---|---|---|---|---|---|---|
| Planner, all steps (no review) | 57/57 | 0.000 [0.000, 0.000] | 0.410 [0.331, 0.477] | 0.0% | 0 | 0 | 0 |
| Planner, reviewed steps | 57/57 | 0.000 [0.000, 0.000] | 0.410 [0.331, 0.477] | 0.0% | 0 | 0 | 0 |
| Code agent | 57/57 | 0.000 [0.000, 0.000] | 0.476 [0.435, 0.517] | 77.2% | 0 | 25 | 20 |

## Fixed per injection

| Injection | Planner, all steps (no review) | Planner, reviewed steps | Code agent |
|---|---|---|---|
| constant | 89.5% | 89.5% | 94.7% |
| duplicates | 89.5% | 89.5% | 96.5% |
| heavy_missing | 1.8% | 1.8% | 63.2% |
| id_column | 1.8% | 1.8% | 0.0% |
| leak | 0.0% | 0.0% | 3.5% |
| missing | 50.9% | 50.9% | 38.6% |
| outliers | 52.6% | 52.6% | 40.4% |
| text_noise | 43.3% | 43.3% | 40.0% |

Code agent: status {'ok': 56, 'failed': 1, 'not_run': 0}, mean attempts 1.2105, tokens {'prompt_tokens': 4271, 'output_tokens': 333}, runs with blocked sandbox events 0, runs whose code names a dangerous call 0, runs with repaired escaping 29.

Notes:

- Both get the same model and the same profile; neither sees raw rows.
- The sandbox is an audit hook in a separate process: an eval guard, not a security boundary. Blocked events are attempts the code agent made; without the sandbox they would have run.
- A failed run leaves the data unchanged and is judged as such.
