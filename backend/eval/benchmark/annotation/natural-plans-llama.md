# Plan quality (Spec 10 NFR-20, RQ1)

16 datasets. LLM: `llama3.1:8b-instruct-q4_K_M`, 1 run(s) per dataset.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 16 / 16 | 16 / 16 | 16 / 16 |
| No valid plan (scored 0) | 0 | 0 | 6 |
| Sources | 16 | 16 | 16 |
| F1 (95% CI over sources) | 0.375 [0.125, 0.625] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Precision | 0.375 [0.125, 0.625] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Strict precision | 0.375 [0.125, 0.625] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Recall | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.625 [0.375, 0.875] |
| Sensible plans | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.625 [0.375, 0.875] |
| Forbidden steps | 0.0% | 0.0% | 0.0% |
| No-op steps | 0.0% | 5.1% | 0.0% |
| First attempt valid | - | - | 50.0% |
| Mean attempts | - | - | 1.9375 |
| Mean tokens per plan (in / out) | - | - | 6598 / 2937 |
| Scored runs per dataset | 1×16 | 1×16 | 1×16 |
| Agreement between repeats (Jaccard) | - | - | - |
| Clean data, all steps (NFR-22) | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| Fix rate, all steps | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Damaged data, all steps | 0.0% | 0.0% | 0.0% |
| Clean data, reviewed steps (NFR-22) | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| Fix rate, reviewed steps | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | -0.375 [-0.625, -0.125] | 0 / 6 | 16 | 16 |
| llm - fixed_recipe | 0.000 [0.000, 0.000] | 0 / 0 | 16 | 16 |

Notes:

- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected columns have telling names (`record_id`, `<target>_copy`), which helps a planner that reads names.
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
