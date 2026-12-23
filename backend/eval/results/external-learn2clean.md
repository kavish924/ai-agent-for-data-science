# Outside cleaning tool: learn2clean (Spec 10 NFR-28)

Learn2Clean 2.0.0, commit `d188fcb990f246b39b2fba3eea8ab6528b14e2f1`, Python 3.11.18, setting `default`, seeds [0, 1, 2]. 57 tables from 19 sources, 171 runs, limit 600 s per run.

Packages: pandas 2.3.3, numpy 1.26.4, scikit-learn 1.8.0, torch 2.2.0, stable-baselines3 2.4.1, gymnasium 1.0.0, recordlinkage 0.16, datasketch 1.9.0

| | Value |
|---|---|
| Fix rate, all injections (95% CI over sources) | 0.147 [0.133, 0.168] |
| Fix rate, injections the tool claims | 0.364 [0.337, 0.411] |
| Clean | 0.000 [0.000, 0.000] |
| Damaged runs | 0.0% |
| Runs with target dropped | 0 |
| Runs with target values changed | 0 |
| Runs with rows lost | 0 |
| Runs with a forbidden column dropped | 0 |
| Failed runs, scored on the unchanged table | 0/171 (crashed 0, timeout 0, unreadable 0) |
| Seconds per run, median / max | 27.6 / 251.1 |

The tool claims: duplicates, missing, outliers.

## Fixed per injection

| Injection | Claimed | Fixed |
|---|---|---|
| constant | no | 0.0% |
| duplicates | yes | 7.0% |
| heavy_missing | no | 0.0% |
| id_column | no | 0.0% |
| leak | no | 0.0% |
| missing | yes | 99.4% |
| outliers | yes | 2.9% |
| text_noise | no | 0.0% |

## Done around the tool

- The tool gets the features only; the target is held out and put back row by row, by row number.
- Tables go in and out as CSV files, read with the tool's own pandas and its default options.
- The tool runs in its own process, without API keys, in an empty temporary folder.
- The target is given to the tool as a separate file, because its reward and its feature selection learn from it.
- The tool ships no script for an arbitrary table. The runner follows its PPO tutorial (`09_sequential_sb3_ppo.py`): same environment, observer, agent settings and 5,000 training steps, then one greedy episode.
- Actions: the four of that tutorial that clean (exact deduplication, mean and most-frequent imputation, IQR outliers) with their class defaults; its two scaling actions are left out. The tool ships more: with all 18 deduplication, imputation, outlier and feature-selection actions a small table (titanic) already took more time than the limit, so the full set was not run.
- Reward: the tutorial's Titanic reward made generic, with 5-fold cross-validation instead of one split and R2 instead of accuracy for a numeric target. It matches the target to the remaining rows by row number.
- Environment settings that the repository does not ship (step limit, penalties) are the class defaults.
- Actions and rewards already computed on the same data are remembered. They are deterministic, so only the time changes.
- No Weights & Biases, no Hydra: neither takes part in the cleaning.
