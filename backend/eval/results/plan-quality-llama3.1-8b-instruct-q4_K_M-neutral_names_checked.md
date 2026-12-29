# Ablation `neutral_names_checked` (Spec 10 NFR-23, RQ5)

57 datasets. LLM: `llama3.1:8b-instruct-q4_K_M`, 1 run(s) per dataset.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 57 / 57 |
| No valid plan (scored 0) | 0 | 0 | 30 |
| Sources | 19 | 19 | 19 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.930 [0.927, 0.933] | 0.333 [0.202, 0.467] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.443 [0.263, 0.628] |
| Strict precision | 1.000 [1.000, 1.000] | 0.949 [0.922, 0.973] | 0.440 [0.262, 0.623] |
| Recall | 0.413 [0.396, 0.433] | 0.869 [0.864, 0.875] | 0.276 [0.168, 0.383] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Forbidden steps | 0.0% | 0.0% | 0.9% |
| No-op steps | 0.0% | 3.3% | 0.2% |
| First attempt valid | - | - | 29.8% |
| Mean attempts | - | - | 2.2807 |
| Mean tokens per plan (in / out) | - | - | 7788 / 3818 |
| Scored runs per dataset | 1×57 | 1×57 | 1×57 |
| Agreement between repeats (Jaccard) | - | - | - |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.867 [0.863, 0.870] | 0.278 [0.170, 0.387] |
| Damaged data, all steps | 0.0% | 0.0% | 7.0% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.867 [0.863, 0.870] | 0.276 [0.166, 0.384] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 0.0% (n=57) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 43.9% (n=57) |
| leak | 0.0% (n=57) | 100.0% (n=57) | 45.6% (n=57) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 19.3% (n=57) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 10.5% (n=57) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 38.6% (n=57) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 3.3% (n=30) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 47.4% (n=57) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | -0.251 [-0.379, -0.123] | 5 / 14 | 19 | 57 |
| llm - fixed_recipe | -0.597 [-0.729, -0.461] | 0 / 19 | 19 | 57 |

Notes:

- With the exact copy check: the profile flags the leak column as `target_copy`, and `fixed_recipe` drops flagged columns.
- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected id, constant and leak columns have neutral names (`field_a`, `field_b`, `field_c`).
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
