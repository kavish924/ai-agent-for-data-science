# Plan quality (Spec 10 NFR-20, RQ1)

57 datasets. LLM: `qwen2.5:14b-instruct-q4_K_M`, 3 run(s) per dataset.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 171 / 171 |
| No valid plan (scored 0) | 0 | 0 | 7 |
| Sources | 19 | 19 | 19 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.849 [0.842, 0.857] | 0.700 [0.650, 0.747] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.957 [0.906, 0.998] |
| Strict precision | 1.000 [1.000, 1.000] | 0.953 [0.928, 0.975] | 0.944 [0.893, 0.986] |
| Recall | 0.413 [0.396, 0.433] | 0.738 [0.727, 0.751] | 0.561 [0.511, 0.609] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Forbidden steps | 0.0% | 0.0% | 0.2% |
| No-op steps | 0.0% | 3.2% | 0.8% |
| First attempt valid | - | - | 77.2% |
| Mean attempts | - | - | 1.2807 |
| Mean tokens per plan (in / out) | - | - | 4926 / 964 |
| Scored runs per dataset | 1×57 | 1×57 | 3×57 |
| Agreement between repeats (Jaccard) | - | - | 0.9718 (57 datasets) |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.537 [0.455, 0.603] |
| Damaged data, all steps | 0.0% | 0.0% | 1.8% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.533 [0.452, 0.597] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 1.8% (n=171) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 90.6% (n=171) |
| leak | 0.0% (n=57) | 0.0% (n=57) | 89.5% (n=171) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 65.5% (n=171) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 1.8% (n=171) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 55.6% (n=171) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 48.9% (n=90) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 95.9% (n=171) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | 0.116 [0.064, 0.165] | 17 / 2 | 19 | 57 |
| llm - fixed_recipe | -0.149 [-0.197, -0.105] | 0 / 19 | 19 | 57 |

Notes:

- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected columns have telling names (`record_id`, `<target>_copy`), which helps a planner that reads names.
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
