# Ablation `neutral_names` (Spec 10 NFR-23, RQ5)

57 datasets. LLM: `gemini-3.5-flash-lite`, 1 run(s) per dataset.

**Incomplete LLM run: 2 of 57 runs got no answer from the provider.** The LLM column covers only the rest; compare planners with the paired table, not the means.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 55 / 57 |
| No valid plan (scored 0) | 0 | 0 | 0 |
| Sources | 19 | 19 | 19 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.849 [0.842, 0.857] | 0.767 [0.726, 0.807] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| Strict precision | 1.000 [1.000, 1.000] | 0.953 [0.928, 0.975] | 0.998 [0.994, 1.000] |
| Recall | 0.413 [0.396, 0.433] | 0.738 [0.727, 0.751] | 0.635 [0.583, 0.687] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Forbidden steps | 0.0% | 0.0% | 0.0% |
| No-op steps | 0.0% | 3.2% | 0.3% |
| First attempt valid | - | - | 81.8% |
| Mean attempts | - | - | 1.1818 |
| Mean tokens per plan (in / out) | - | - | 4970 / 589 |
| Scored runs per dataset | 1×57 | 1×57 | 1×55 |
| Agreement between repeats (Jaccard) | - | - | - |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.611 [0.554, 0.667] |
| Damaged data, all steps | 0.0% | 0.0% | 0.0% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.611 [0.554, 0.667] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 9.1% (n=55) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 100.0% (n=55) |
| leak | 0.0% (n=57) | 0.0% (n=57) | 20.0% (n=55) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 89.1% (n=55) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 52.7% (n=55) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 54.5% (n=55) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 96.7% (n=30) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 100.0% (n=55) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | 0.183 [0.142, 0.226] | 18 / 0 | 19 | 55 |
| llm - fixed_recipe | -0.082 [-0.121, -0.043] | 2 / 14 | 19 | 55 |

Notes:

- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected id, constant and leak columns have neutral names (`field_a`, `field_b`, `field_c`).
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
