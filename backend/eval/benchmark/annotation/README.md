# Natural golden plans: labelling kit (Spec 10 NFR-21)

`sheet-blank.csv` has one row per candidate cleaning step for the 16 uncorrupted OpenML
datasets (375 rows). The candidates come from fixed profile rules plus every step the
Flash-Lite planner proposed on the same data. The sheet does not say which rows came from the
planner, so labels are not biased toward it.

1. Two people each copy the sheet (`annotator_a.csv`, `annotator_b.csv`) and fill in `label`
   on every row on their own, without talking to each other:
   - `required`: a sensible plan must contain this step
   - `acceptable`: a reviewer would approve it, but it is not needed
   - `harmful`: a sensible plan must not contain it
   Use `note` for the reason when it is not obvious. Every row needs a label.
2. `python -m eval.annotate score annotator_a.csv annotator_b.csv` reports Cohen's κ and lists
   the disagreements.
3. Settle the disagreements together into `adjudicated.csv`, then run
   `python -m eval.annotate golden adjudicated.csv`.
4. Score the planners on natural data:
   `python -m eval.plan_quality --live --cache eval/cache --golden eval/benchmark/annotation/golden.json --data-dir eval/benchmark/data --stem plan-quality-natural`

`natural-plans-flash-lite.*` holds the plans used for the pool. Its metrics are meaningless
because the golden file it was scored against has no labels yet.

Labels must come from people. No code or LLM fills them in.
