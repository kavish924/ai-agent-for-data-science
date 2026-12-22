# Ablation `neutral_names_checked` (Spec 10 NFR-23, RQ5)

57 datasets. LLM: `qwen2.5:14b-instruct-q4_K_M`, 1 run(s) per dataset.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 57 / 57 |
| No valid plan (scored 0) | 0 | 0 | 2 |
| Sources | 19 | 19 | 19 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.930 [0.927, 0.933] | 0.690 [0.631, 0.737] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.963 [0.889, 1.000] |
| Strict precision | 1.000 [1.000, 1.000] | 0.949 [0.922, 0.973] | 0.946 [0.868, 0.997] |
| Recall | 0.413 [0.396, 0.433] | 0.869 [0.864, 0.875] | 0.544 [0.493, 0.590] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Forbidden steps | 0.0% | 0.0% | 0.0% |
| No-op steps | 0.0% | 3.3% | 1.1% |
| First attempt valid | - | - | 82.5% |
| Mean attempts | - | - | 1.2105 |
| Mean tokens per plan (in / out) | - | - | 4799 / 1013 |
| Scored runs per dataset | 1×57 | 1×57 | 1×57 |
| Agreement between repeats (Jaccard) | - | - | - |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.867 [0.863, 0.870] | 0.521 [0.441, 0.586] |
| Damaged data, all steps | 0.0% | 0.0% | 0.0% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.867 [0.863, 0.870] | 0.521 [0.441, 0.586] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 5.3% (n=57) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 96.5% (n=57) |
| leak | 0.0% (n=57) | 100.0% (n=57) | 96.5% (n=57) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 52.6% (n=57) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 1.8% (n=57) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 50.9% (n=57) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 26.7% (n=30) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 96.5% (n=57) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | 0.107 [0.049, 0.153] | 18 / 1 | 19 | 57 |
| llm - fixed_recipe | -0.240 [-0.300, -0.193] | 0 / 19 | 19 | 57 |

Notes:

- With the exact copy check: the profile flags the leak column as `target_copy`, and `fixed_recipe` drops flagged columns.
- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected id, constant and leak columns have neutral names (`field_a`, `field_b`, `field_c`).
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
