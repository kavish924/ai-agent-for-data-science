# Plan quality (Spec 10 NFR-20, RQ1)

57 datasets. LLM: `gemini-3.5-flash`, 3 run(s) per dataset.

**Incomplete LLM run: 54 of 171 runs got no answer from the provider.** The LLM column covers only the rest; compare planners with the paired table, not the means.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 117 / 171 |
| No valid plan (scored 0) | 0 | 0 | 0 |
| Sources | 19 | 19 | 19 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.849 [0.842, 0.857] | 0.936 [0.913, 0.957] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.999 [0.997, 1.000] |
| Strict precision | 1.000 [1.000, 1.000] | 0.953 [0.928, 0.975] | 0.993 [0.980, 1.000] |
| Recall | 0.413 [0.396, 0.433] | 0.738 [0.727, 0.751] | 0.886 [0.848, 0.921] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.342 [0.175, 0.517] |
| Forbidden steps | 0.0% | 0.0% | 0.2% |
| No-op steps | 0.0% | 3.2% | 0.8% |
| First attempt valid | - | - | 100.0% |
| Mean attempts | - | - | 1 |
| Mean tokens per plan (in / out) | - | - | 3958 / 429 |
| Scored runs per dataset | 1×57 | 1×57 | 3×3, 2×54 |
| Agreement between repeats (Jaccard) | - | - | 0.92 (57 datasets) |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.123 [0.018, 0.263] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.787 [0.697, 0.853] |
| Damaged data, all steps | 0.0% | 0.0% | 0.9% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.123 [0.018, 0.263] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.784 [0.694, 0.852] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 65.0% (n=117) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 100.0% (n=117) |
| leak | 0.0% (n=57) | 0.0% (n=57) | 95.7% (n=117) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 94.9% (n=117) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 94.9% (n=117) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 57.3% (n=117) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 100.0% (n=63) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 100.0% (n=117) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | 0.352 [0.325, 0.376] | 19 / 0 | 19 | 57 |
| llm - fixed_recipe | 0.087 [0.061, 0.111] | 18 / 1 | 19 | 57 |

Notes:

- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected columns have telling names (`record_id`, `<target>_copy`), which helps a planner that reads names.
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
