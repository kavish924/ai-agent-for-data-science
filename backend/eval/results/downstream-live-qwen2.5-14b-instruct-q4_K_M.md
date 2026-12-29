# Downstream utility (Spec 10 NFR-19, RQ2)

Planner: `qwen2.5:14b-instruct-q4_K_M`. 19 sources, seeds [1, 2, 3], at most 2000 rows per source.

## full - classification (f1_macro)

| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L | Sources | Failed runs | No provider answer |
|---|---|---|---|---|---|---|---|---|
| clean | 0.7708 | 0.7657 | 0.0052 | +0.3335 [+0.2568, +0.4221] | 14/0/0 | 14 | 0 | 0 |
| raw | 0.9999 | 0.4322 | 0.5677 | +0.0000 [+0.0000, +0.0000] | 0/14/0 | 14 | 0 | 0 |
| baseline | 0.9457 | 0.4559 | 0.4898 | +0.0237 [-0.0061, +0.0600] | 5/7/2 | 14 | 0 | 0 |
| agent | 0.7586 | 0.7484 | 0.0102 | +0.3155 [+0.2410, +0.4006] | 13/0/0 | 13 | 3 | 0 |
| agent_reviewed | 0.7638 | 0.7365 | 0.0273 | +0.3036 [+0.2300, +0.3853] | 13/0/0 | 13 | 3 | 0 |
| golden | 0.7589 | 0.7571 | 0.0017 | +0.3249 [+0.2485, +0.4130] | 14/0/0 | 14 | 0 | 0 |

## full - regression (r2)

| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L | Sources | Failed runs | No provider answer |
|---|---|---|---|---|---|---|---|---|
| clean | 0.8231 | 0.8119 | 0.0112 | +0.8921 [+0.8058, +0.9948] | 5/0/0 | 5 | 0 | 0 |
| raw | 1.0 | -0.0802 | 1.0802 | +0.0000 [+0.0000, +0.0000] | 0/5/0 | 5 | 0 | 0 |
| baseline | 0.9627 | -0.0802 | 1.0429 | +0.0000 [-0.0006, +0.0006] | 0/4/1 | 5 | 0 | 0 |
| agent | 0.7959 | 0.8297 | -0.0338 | +0.9184 [+0.8278, +1.0328] | 4/0/0 | 4 | 3 | 0 |
| agent_reviewed | 0.7959 | 0.8297 | -0.0338 | +0.9184 [+0.8278, +1.0328] | 4/0/0 | 4 | 3 | 0 |
| golden | 0.8091 | 0.8126 | -0.0034 | +0.8928 [+0.8057, +0.9899] | 5/0/0 | 5 | 0 | 0 |

## no_leak - classification (f1_macro)

| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L | Sources | Failed runs | No provider answer |
|---|---|---|---|---|---|---|---|---|
| clean | 0.7708 | 0.7657 | 0.0052 | +0.0064 [-0.0023, +0.0172] | 10/2/2 | 14 | 0 | 0 |
| raw | 0.7599 | 0.7592 | 0.0006 | +0.0000 [+0.0000, +0.0000] | 0/14/0 | 14 | 0 | 0 |
| baseline | 0.7521 | 0.752 | 0.0001 | -0.0072 [-0.0169, +0.0017] | 4/2/8 | 14 | 0 | 0 |
| agent | 0.7562 | 0.7604 | -0.0042 | -0.0021 [-0.0104, +0.0055] | 7/1/5 | 13 | 3 | 0 |
| agent_reviewed | 0.7562 | 0.7604 | -0.0042 | -0.0021 [-0.0104, +0.0055] | 7/1/5 | 13 | 3 | 0 |
| golden | 0.7589 | 0.7571 | 0.0017 | -0.0021 [-0.0098, +0.0056] | 6/3/5 | 14 | 0 | 0 |

## no_leak - regression (r2)

| Arm | CV | Clean test | Optimism | Diff vs raw (95% CI) | W/T/L | Sources | Failed runs | No provider answer |
|---|---|---|---|---|---|---|---|---|
| clean | 0.8231 | 0.8119 | 0.0112 | -0.0251 [-0.0796, +0.0176] | 2/1/2 | 5 | 0 | 0 |
| raw | 0.8113 | 0.837 | -0.0256 | +0.0000 [+0.0000, +0.0000] | 0/5/0 | 5 | 0 | 0 |
| baseline | 0.8038 | 0.8376 | -0.0338 | +0.0007 [-0.0064, +0.0076] | 3/0/2 | 5 | 0 | 0 |
| agent | 0.8045 | 0.8268 | -0.0223 | -0.0026 [-0.0107, +0.0031] | 1/3/1 | 5 | 3 | 0 |
| agent_reviewed | 0.8046 | 0.8266 | -0.022 | -0.0028 [-0.0107, +0.0025] | 1/3/1 | 5 | 3 | 0 |
| golden | 0.8091 | 0.8126 | -0.0034 | -0.0244 [-0.0767, +0.0066] | 2/0/3 | 5 | 0 | 0 |

Notes:

- Clean test: source rows split off before corruption, injected columns empty. Optimism = CV - clean test.
- Differences are paired by source (seeds averaged first); the CI resamples sources. With few regression sources it is only indicative.
- `agent_reviewed` uses the golden reviewer, which knows the ground truth: optimistic.
- All arms use the app's pipeline, so `raw` is already imputed, encoded and has ID-like columns excluded.
- `clean` is a reference, not an upper bound: the model is chosen by CV per arm, and a different choice can cost more than the corruption does.
- An arm can lose the target copy by accident: IQR clipping flattens an imbalanced two-value numeric column to one value. That is not leakage detection.
