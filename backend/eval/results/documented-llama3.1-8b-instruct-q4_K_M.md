# Documented problems in real tables (NFR-29)

Model: llama3.1:8b-instruct-q4_K_M. Tables: 19. Complete: True.

| Planner | Runs | Failed | Documented columns removed | Tables with all removed [95% CI] | Useful columns removed per table | Better / worse than strict rule (p) | than loose rule (p) |
|---|---|---|---|---|---|---|---|
| rule_based/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| fixed_recipe/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| fixed_recipe_checked/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| single_column_strict/original | 19 | 0 | 0.289 | 5/19 [0.09, 0.51] | 0.00 |  |  |
| single_column_loose/original | 19 | 0 | 0.577 | 10/19 [0.29, 0.76] | 0.16 |  |  |
| llm/original | 57 | 36 | 0.053 | 1/19 [0.00, 0.26] | 0.74 | 1 / 6 (0.125) | 1 / 12 (0.003) |
| llm/neutral | 57 | 36 | 0.026 | 0/19 [0.00, 0.18] | 0.21 | 0 / 5 (0.062) | 0 / 13 (0.000) |
| llm/asked | 57 | 54 | 0.053 | 1/19 [0.00, 0.26] | 0.21 | 1 / 6 (0.125) | 1 / 13 (0.002) |
