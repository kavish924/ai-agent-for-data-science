# Ablation `neutral_names` (Spec 10 NFR-23, RQ5)

57 datasets. LLM: `llama3.1:8b-instruct-q4_K_M`, 1 run(s) per dataset.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 57 / 57 |
| No valid plan (scored 0) | 0 | 0 | 28 |
| Sources | 19 | 19 | 19 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.849 [0.842, 0.857] | 0.339 [0.204, 0.461] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.484 [0.293, 0.658] |
| Strict precision | 1.000 [1.000, 1.000] | 0.953 [0.928, 0.975] | 0.481 [0.292, 0.657] |
| Recall | 0.413 [0.396, 0.433] | 0.738 [0.727, 0.751] | 0.267 [0.162, 0.365] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Forbidden steps | 0.0% | 0.0% | 1.3% |
| No-op steps | 0.0% | 3.2% | 0.7% |
| First attempt valid | - | - | 35.1% |
| Mean attempts | - | - | 2.1579 |
| Mean tokens per plan (in / out) | - | - | 7318 / 4372 |
| Scored runs per dataset | 1×57 | 1×57 | 1×57 |
| Agreement between repeats (Jaccard) | - | - | - |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.265 [0.161, 0.361] |
| Damaged data, all steps | 0.0% | 0.0% | 10.5% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.263 [0.160, 0.360] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 0.0% (n=57) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 49.1% (n=57) |
| leak | 0.0% (n=57) | 0.0% (n=57) | 31.6% (n=57) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 8.8% (n=57) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 12.3% (n=57) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 43.9% (n=57) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 3.3% (n=30) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 50.9% (n=57) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | -0.245 [-0.377, -0.126] | 4 / 14 | 19 | 57 |
| llm - fixed_recipe | -0.510 [-0.644, -0.388] | 0 / 19 | 19 | 57 |

Notes:

- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected id, constant and leak columns have neutral names (`field_a`, `field_b`, `field_c`).
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
