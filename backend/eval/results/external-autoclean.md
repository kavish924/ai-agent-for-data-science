# Outside cleaning tool: autoclean (Spec 10 NFR-28)

py-AutoClean 1.1.3, Python 3.13.14, setting `cleaning`, seeds [0]. 57 tables from 19 sources, 57 runs, limit 600 s per run.

Packages: pandas 2.3.3, numpy 2.4.6, scikit-learn 1.9.1

| | Value |
|---|---|
| Fix rate, all injections (95% CI over sources) | 0.192 [0.108, 0.275] |
| Fix rate, injections the tool claims | 0.474 [0.263, 0.684] |
| Clean | 0.000 [0.000, 0.000] |
| Damaged runs | 0.0% |
| Runs with target dropped | 0 |
| Runs with target values changed | 0 |
| Runs with rows lost | 0 |
| Runs with a forbidden column dropped | 0 |
| Failed runs, scored on the unchanged table | 30/57 (crashed 30, timeout 0, unreadable 0) |
| Seconds per run, median / max | 1.5 / 24.6 |

The tool claims: duplicates, missing, outliers.

## Fixed per injection

| Injection | Claimed | Fixed |
|---|---|---|
| constant | no | 0.0% |
| duplicates | yes | 47.4% |
| heavy_missing | no | 0.0% |
| id_column | no | 0.0% |
| leak | no | 0.0% |
| missing | yes | 47.4% |
| outliers | yes | 47.4% |
| text_noise | no | 0.0% |

## Done around the tool

- The tool gets the features only; the target is held out and put back row by row, by row number.
- Tables go in and out as CSV files, read with the tool's own pandas and its default options.
- The tool runs in its own process, without API keys, in an empty temporary folder.
- AutoClean renumbers the rows after it drops duplicates. The same `drop_duplicates()` is repeated outside the tool, only to know which input row each output row is.
- `logfile=False`: no log file is written.
- Setting: duplicates, missing values and outliers on their automatic options (`outliers="winz"`); no encoding, no date extraction.

## Failed runs

- titanic__s3.csv seed 0: crashed after 1.2 s: TypeError: Invalid value '2.5' for dtype 'Int64'
- housing__s1.csv seed 0: crashed after 3.4 s: TypeError: Invalid value '1164.5' for dtype 'Int64'
- housing__s2.csv seed 0: crashed after 3.2 s: TypeError: Invalid value '5269.625' for dtype 'Int64'
- housing__s3.csv seed 0: crashed after 3.7 s: TypeError: Invalid value '1164.5' for dtype 'Int64'
- credit-g__s1.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '48.5' for dtype 'Int64'
- credit-g__s2.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '3.5' for dtype 'Int64'
- credit-g__s3.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '4.5' for dtype 'Int64'
- diabetes__s1.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '192.5' for dtype 'Int64'
- diabetes__s2.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '44.625' for dtype 'Int64'
- diabetes__s3.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '273.375' for dtype 'Int64'
- adult__s1.csv seed 0: crashed after 20.4 s: TypeError: Invalid value '71.5' for dtype 'Int64'
- adult__s2.csv seed 0: crashed after 20.6 s: TypeError: Invalid value '382015.75' for dtype 'Int64'
- bank-marketing__s1.csv seed 0: crashed after 10.3 s: TypeError: Invalid value '33.5' for dtype 'Int64'
- bank-marketing__s2.csv seed 0: crashed after 12.0 s: TypeError: Invalid value '578.5' for dtype 'Int64'
- bank-marketing__s3.csv seed 0: crashed after 16.3 s: TypeError: Invalid value '2.5' for dtype 'Int64'
- blood-transfusion__s1.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '14.5' for dtype 'Int64'
- blood-transfusion__s2.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '16.5' for dtype 'Int64'
- blood-transfusion__s3.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '24.5' for dtype 'Int64'
- breast-w__s1.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '9.75' for dtype 'Int64'
- breast-w__s2.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '8.5' for dtype 'Int64'
- breast-w__s3.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '9.75' for dtype 'Int64'
- kc1__s2.csv seed 0: crashed after 1.6 s: TypeError: Invalid value '2.5' for dtype 'Int64'
- ilpd__s1.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '467.5' for dtype 'Int64'
- ilpd__s2.csv seed 0: crashed after 1.2 s: TypeError: Invalid value '399.25' for dtype 'Int64'
- ilpd__s3.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '66.25' for dtype 'Int64'
- vehicle__s1.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '80.5' for dtype 'Int64'
- vehicle__s3.csv seed 0: crashed after 1.1 s: TypeError: Invalid value '58.5' for dtype 'Int64'
- house-prices__s1.csv seed 0: crashed after 1.7 s: TypeError: Invalid value '410.625' for dtype 'Int64'
- house-prices__s2.csv seed 0: crashed after 1.7 s: TypeError: Invalid value '413.125' for dtype 'Int64'
- house-prices__s3.csv seed 0: crashed after 1.7 s: TypeError: Invalid value '410.625' for dtype 'Int64'
