# Plan quality (Spec 10 NFR-20, RQ1)

57 datasets. LLM: `llama3.1:8b-instruct-q4_K_M`, 3 run(s) per dataset.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 171 / 171 |
| No valid plan (scored 0) | 0 | 0 | 69 |
| Sources | 19 | 19 | 19 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.849 [0.842, 0.857] | 0.375 [0.256, 0.489] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.572 [0.379, 0.747] |
| Strict precision | 1.000 [1.000, 1.000] | 0.953 [0.928, 0.975] | 0.562 [0.377, 0.734] |
| Recall | 0.413 [0.396, 0.433] | 0.738 [0.727, 0.751] | 0.289 [0.197, 0.378] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Forbidden steps | 0.0% | 0.0% | 1.2% |
| No-op steps | 0.0% | 3.2% | 0.9% |
| First attempt valid | - | - | 36.8% |
| Mean attempts | - | - | 2.1404 |
| Mean tokens per plan (in / out) | - | - | 7287 / 2120 |
| Scored runs per dataset | 1×57 | 1×57 | 3×57 |
| Agreement between repeats (Jaccard) | - | - | 1.0 (57 datasets) |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.277 [0.185, 0.365] |
| Damaged data, all steps | 0.0% | 0.0% | 7.0% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.272 [0.184, 0.359] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 3.5% (n=171) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 26.3% (n=171) |
| leak | 0.0% (n=57) | 0.0% (n=57) | 50.9% (n=171) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 26.3% (n=171) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 10.5% (n=171) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 33.3% (n=171) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 6.7% (n=90) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 59.7% (n=171) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | -0.208 [-0.324, -0.097] | 5 / 14 | 19 | 57 |
| llm - fixed_recipe | -0.474 [-0.596, -0.360] | 0 / 19 | 19 | 57 |

Notes:

- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected columns have telling names (`record_id`, `<target>_copy`), which helps a planner that reads names.
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
