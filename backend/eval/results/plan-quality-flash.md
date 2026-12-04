# Plan quality (Spec 10 NFR-20, RQ1)

57 datasets. LLM: `gemini-3.5-flash`, 3 run(s) per dataset.

**Incomplete LLM run: 127 of 171 runs got no answer from the provider.** The LLM column covers only the rest; compare planners with the paired table, not the means.

| Metric | rule_based | fixed_recipe | llm |
|---|---|---|---|
| Runs scored / planned | 57 / 57 | 57 / 57 | 44 / 171 |
| No valid plan (scored 0) | 0 | 0 | 0 |
| Sources | 19 | 19 | 15 |
| F1 (95% CI over sources) | 0.583 [0.566, 0.602] | 0.849 [0.842, 0.857] | 0.949 [0.931, 0.968] |
| Precision | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| Strict precision | 1.000 [1.000, 1.000] | 0.953 [0.928, 0.975] | 1.000 [1.000, 1.000] |
| Recall | 0.413 [0.396, 0.433] | 0.738 [0.727, 0.751] | 0.907 [0.874, 0.941] |
| Sensible plans | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.400 [0.200, 0.622] |
| Forbidden steps | 0.0% | 0.0% | 0.0% |
| No-op steps | 0.0% | 3.2% | 0.0% |
| First attempt valid | - | - | 100.0% |
| Mean attempts | - | - | 1 |
| Mean tokens per plan (in / out) | - | - | 3444 / 431 |
| Agreement between repeats (Jaccard) | - | - | - |
| Clean data, all steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.178 [0.044, 0.356] |
| Fix rate, all steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.837 [0.797, 0.879] |
| Damaged data, all steps | 0.0% | 0.0% | 0.0% |
| Clean data, reviewed steps (NFR-22) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.178 [0.044, 0.356] |
| Fix rate, reviewed steps | 0.400 [0.389, 0.412] | 0.733 [0.726, 0.741] | 0.837 [0.797, 0.879] |
| Damaged data, reviewed steps | 0.0% | 0.0% | 0.0% |

## Injected problems found

| Injection | rule_based | fixed_recipe | llm |
|---|---|---|---|
| id_column | 0.0% (n=57) | 0.0% (n=57) | 77.3% (n=44) |
| constant | 0.0% (n=57) | 100.0% (n=57) | 100.0% (n=44) |
| leak | 0.0% (n=57) | 0.0% (n=57) | 97.7% (n=44) |
| missing | 100.0% (n=57) | 100.0% (n=57) | 97.7% (n=44) |
| heavy_missing | 100.0% (n=57) | 100.0% (n=57) | 93.2% (n=44) |
| outliers | 0.0% (n=57) | 100.0% (n=57) | 59.1% (n=44) |
| text_noise | 0.0% (n=30) | 100.0% (n=30) | 100.0% (n=21) |
| duplicates | 100.0% (n=57) | 100.0% (n=57) | 100.0% (n=44) |

## Paired F1 difference (shared datasets only)

| Comparison | Difference (95% CI) | Sources won / lost | Sources | Datasets |
|---|---|---|---|---|
| llm - rule_based | 0.359 [0.328, 0.384] | 15 / 0 | 15 | 44 |
| llm - fixed_recipe | 0.101 [0.075, 0.126] | 14 / 0 | 15 | 44 |

Notes:

- Runs and seeds are averaged per source before the CI; the CI resamples sources.
- The corrupted golden accepts any impute, clip, standardize or cast, so precision is lenient; strict precision also requires that the step changes the data.
- Natural ID-like columns have no golden entry outside `samples/`, so dropping one counts against precision.
- The injected columns have telling names (`record_id`, `<target>_copy`), which helps a planner that reads names.
- `rule_based` and `fixed_recipe` were written by the authors of the benchmark.
