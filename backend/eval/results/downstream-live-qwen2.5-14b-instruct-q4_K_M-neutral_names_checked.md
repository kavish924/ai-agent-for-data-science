# Downstream utility (Spec 10 NFR-19, RQ2)

Planner: `qwen2.5:14b-instruct-q4_K_M`. 19 sources, seeds [1, 2, 3], at most 2000 rows per source.

**Ablation `neutral_names_checked` (NFR-23):** the injected id, constant and leak columns have neutral names (`field_a`, `field_b`, `field_c`, or the next free letters). With the exact copy check: the profile flags the leak column as `target_copy`, and `baseline` drops flagged columns.

## full - classification (f1_macro)

| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L | Sources | Failed runs | No provider answer |
|---|---|---|---|---|---|---|---|---|
| clean | 0.7708 | 0.7657 | 0.0052 | +0.3335 [+0.2568, +0.4221] | 14/0/0 | 14 | 0 | 0 |
| raw | 0.9999 | 0.4322 | 0.5677 | +0.0000 [+0.0000, +0.0000] | 0/14/0 | 14 | 0 | 0 |
| baseline | 0.7521 | 0.752 | 0.0001 | +0.3198 [+0.2464, +0.4061] | 14/0/0 | 14 | 0 | 0 |
| agent | 0.7568 | 0.7596 | -0.0028 | +0.3267 [+0.2410, +0.4235] | 13/0/0 | 13 | 3 | 0 |
| agent_reviewed | 0.7568 | 0.7596 | -0.0028 | +0.3267 [+0.2410, +0.4235] | 13/0/0 | 13 | 3 | 0 |
| golden | 0.7589 | 0.7571 | 0.0017 | +0.3249 [+0.2485, +0.4130] | 14/0/0 | 14 | 0 | 0 |

## full - regression (r2)

| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L | Sources | Failed runs | No provider answer |
|---|---|---|---|---|---|---|---|---|
| clean | 0.8231 | 0.8119 | 0.0112 | +0.8921 [+0.8058, +0.9948] | 5/0/0 | 5 | 0 | 0 |
| raw | 1.0 | -0.0802 | 1.0802 | +0.0000 [+0.0000, +0.0000] | 0/5/0 | 5 | 0 | 0 |
| baseline | 0.8038 | 0.8376 | -0.0338 | +0.9178 [+0.8397, +1.0120] | 5/0/0 | 5 | 0 | 0 |
| agent | 0.8003 | 0.848 | -0.0477 | +0.9221 [+0.8432, +1.0133] | 5/0/0 | 5 | 3 | 0 |
| agent_reviewed | 0.8003 | 0.848 | -0.0477 | +0.9221 [+0.8432, +1.0133] | 5/0/0 | 5 | 3 | 0 |
| golden | 0.8091 | 0.8126 | -0.0034 | +0.8928 [+0.8057, +0.9899] | 5/0/0 | 5 | 0 | 0 |

## no_leak - classification (f1_macro)

| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L | Sources | Failed runs | No provider answer |
|---|---|---|---|---|---|---|---|---|
| clean | 0.7708 | 0.7657 | 0.0052 | +0.0064 [-0.0023, +0.0172] | 10/2/2 | 14 | 0 | 0 |
| raw | 0.7599 | 0.7592 | 0.0006 | +0.0000 [+0.0000, +0.0000] | 0/14/0 | 14 | 0 | 0 |
| baseline | 0.7521 | 0.752 | 0.0001 | -0.0072 [-0.0169, +0.0017] | 4/2/8 | 14 | 0 | 0 |
| agent | 0.7563 | 0.7582 | -0.0019 | -0.0043 [-0.0124, +0.0035] | 5/1/7 | 13 | 3 | 0 |
| agent_reviewed | 0.7563 | 0.7582 | -0.0019 | -0.0043 [-0.0124, +0.0035] | 5/1/7 | 13 | 3 | 0 |
| golden | 0.7589 | 0.7571 | 0.0017 | -0.0021 [-0.0098, +0.0056] | 6/3/5 | 14 | 0 | 0 |

## no_leak - regression (r2)

| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L | Sources | Failed runs | No provider answer |
|---|---|---|---|---|---|---|---|---|
| clean | 0.8231 | 0.8119 | 0.0112 | -0.0251 [-0.0796, +0.0176] | 2/1/2 | 5 | 0 | 0 |
| raw | 0.8113 | 0.837 | -0.0256 | +0.0000 [+0.0000, +0.0000] | 0/5/0 | 5 | 0 | 0 |
| baseline | 0.8038 | 0.8376 | -0.0338 | +0.0007 [-0.0064, +0.0076] | 3/0/2 | 5 | 0 | 0 |
| agent | 0.8056 | 0.8408 | -0.0353 | -0.0021 [-0.0080, +0.0029] | 1/2/2 | 5 | 2 | 0 |
| agent_reviewed | 0.8056 | 0.8408 | -0.0353 | -0.0021 [-0.0080, +0.0029] | 1/2/2 | 5 | 2 | 0 |
| golden | 0.8091 | 0.8126 | -0.0034 | -0.0244 [-0.0767, +0.0066] | 2/0/3 | 5 | 0 | 0 |

Notes:

- Clean test: source rows split off before corruption, injected columns empty. Optimism = CV - clean test.
- Differences are paired by source (seeds averaged first); the CI resamples sources. With few regression sources it is only indicative.
- `agent_reviewed` uses the golden reviewer, which knows the ground truth: optimistic.
- All arms use the app's pipeline, so `raw` is already imputed, encoded and has ID-like columns excluded.
- `clean` is a reference, not an upper bound: the model is chosen by CV per arm, and a different choice can cost more than the corruption does.
- An arm can lose the target copy by accident: IQR clipping flattens an imbalanced two-value numeric column to one value. That is not leakage detection.
