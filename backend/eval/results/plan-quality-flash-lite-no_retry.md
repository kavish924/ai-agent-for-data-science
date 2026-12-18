# Ablation `no_retry` (Spec 10 NFR-23, RQ5)

57 datasets. LLM: `gemini-3.5-flash-lite`, 1 run(s) per dataset.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 57 / 57 |
| No valid plan (scored 0) | 0 | 0 | 2 |
| Sources | 19 | 19 | 19 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.849 [0.842, 0.857] | 0.811 [0.754, 0.862] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.961 [0.908, 0.996] |
| Strict precision | 1.000 [1.000, 1.000] | 0.953 [0.928, 0.975] | 0.961 [0.908, 0.996] |
| Recall | 0.413 [0.396, 0.433] | 0.738 [0.727, 0.751] | 0.711 [0.648, 0.772] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.018 [0.000, 0.053] |
| Forbidden steps | 0.0% | 0.0% | 0.0% |
| No-op steps | 0.0% | 3.2% | 0.0% |
| First attempt valid | - | - | 96.5% |
| Mean attempts | - | - | 1 |
| Mean tokens per plan (in / out) | - | - | 3996 / 523 |
| Scored runs per dataset | 1×57 | 1×57 | 1×57 |
| Agreement between repeats (Jaccard) | - | - | - |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.699 [0.637, 0.761] |
| Damaged data, all steps | 0.0% | 0.0% | 0.0% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.699 [0.637, 0.761] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 12.3% (n=57) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 96.5% (n=57) |
| leak | 0.0% (n=57) | 0.0% (n=57) | 94.7% (n=57) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 87.7% (n=57) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 45.6% (n=57) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 50.9% (n=57) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 93.3% (n=30) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 94.7% (n=57) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | 0.227 [0.170, 0.279] | 17 / 2 | 19 | 57 |
| llm - fixed_recipe | -0.038 [-0.098, 0.015] | 9 / 10 | 19 | 57 |

Notes:

- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected columns have telling names (`record_id`, `<target>_copy`), which helps a planner that reads names.
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
