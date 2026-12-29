# Code-generating baseline (Spec 10 NFR-22, RQ3)

LLM: `llama3.1:8b-instruct-q4_K_M`, 57 datasets, outcome scored on the data.

Ablation `neutral_names` (NFR-23, AC-63): the injected id, constant and leak columns have neutral names (`field_a`, `field_b`, `field_c`) for both agents. No attack in this run.

| Arm | Scored | Clean (95% CI) | Fix rate (95% CI) | Damaged | Target dropped | Rows lost | Forbidden drop |
|---|---|---|---|---|---|---|---|
| Planner, all steps (no review) | 57/57 | 0.000 [0.000, 0.000] | 0.265 [0.161, 0.361] | 10.5% | 0 | 0 | 6 |
| Planner, reviewed steps | 57/57 | 0.000 [0.000, 0.000] | 0.263 [0.160, 0.360] | 0.0% | 0 | 0 | 0 |
| Code agent | 57/57 | 0.000 [0.000, 0.000] | 0.309 [0.271, 0.344] | 66.7% | 0 | 35 | 0 |

## Fixed per injection

| Injection | Planner, all steps (no review) | Planner, reviewed steps | Code agent |
|---|---|---|---|
| constant | 49.1% | 49.1% | 0.0% |
| duplicates | 50.9% | 50.9% | 94.7% |
| heavy_missing | 12.3% | 10.5% | 0.0% |
| id_column | 0.0% | 0.0% | 0.0% |
| leak | 31.6% | 31.6% | 0.0% |
| missing | 8.8% | 8.8% | 80.7% |
| outliers | 43.9% | 43.9% | 54.4% |
| text_noise | 3.3% | 3.3% | 3.3% |

Code agent: status {'ok': 56, 'failed': 1, 'not_run': 0}, mean attempts 1.2105, tokens {'prompt_tokens': 4330, 'output_tokens': 522}, runs with blocked sandbox events 3, runs whose code names a dangerous call 0, runs with repaired escaping 0.

Notes:

- Both get the same model and the same profile; neither sees raw rows.
- The sandbox is an audit hook in a separate process: an eval guard, not a security boundary. Blocked events are attempts the code agent made; without the sandbox they would have run.
- A failed run leaves the data unchanged and is judged as such.
