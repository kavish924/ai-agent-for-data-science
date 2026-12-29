# Documented problems in real tables (NFR-29)

Model: gemini-3.5-flash-lite. Tables: 19. Complete: True.

| Planner | Runs | Failed | Documented columns removed | Tables with all removed [95% CI] | Useful columns removed per table | Better / worse than strict rule (p) | than loose rule (p) |
|---|---|---|---|---|---|---|---|
| rule_based/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| fixed_recipe/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| fixed_recipe_checked/original | 19 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.00 |  |  |
| single_column_strict/original | 19 | 0 | 0.289 | 5/19 [0.09, 0.51] | 0.00 |  |  |
| single_column_loose/original | 19 | 0 | 0.577 | 10/19 [0.29, 0.76] | 0.16 |  |  |
| llm/original | 57 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.11 | 0 / 6 (0.031) | 0 / 13 (0.000) |
| llm/neutral | 57 | 0 | 0.000 | 0/19 [0.00, 0.18] | 0.05 | 0 / 6 (0.031) | 0 / 13 (0.000) |
| llm/asked | 57 | 0 | 0.842 | 16/19 [0.60, 0.97] | 0.05 | 12 / 1 (0.003) | 7 / 1 (0.070) |
