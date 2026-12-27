# Documented problems in real tables (NFR-29)

Model: qwen2.5:14b-instruct-q4_K_M. Tables: 19. Complete: True.

| Planner | Runs | Failed | Documented columns removed | Tables with all removed [95% CI] | Useful columns removed per table | Better / worse than strict rule (p) | than loose rule (p) |
|---|---|---|---|---|---|---|---|
| rule_based/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| fixed_recipe/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| fixed_recipe_checked/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| single_column_strict/original | 19 | 0 | 0.289 | 5/19 [0.09, 0.51] | 0.00 |  |  |
| single_column_loose/original | 19 | 0 | 0.577 | 10/19 [0.29, 0.76] | 0.16 |  |  |
| llm/original | 57 | 6 | 0.057 | 1/19 [0.00, 0.26] | 4.21 | 2 / 6 (0.289) | 2 / 13 (0.007) |
| llm/neutral | 57 | 3 | 0.000 | 0/19 [0.00, 0.18] | 1.84 | 0 / 6 (0.031) | 0 / 13 (0.000) |
| llm/asked | 57 | 6 | 0.325 | 6/19 [0.13, 0.57] | 3.58 | 5 / 3 (0.727) | 3 / 7 (0.344) |
