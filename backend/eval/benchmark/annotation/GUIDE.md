# Guide for the two annotators

You get a list of possible cleaning steps for 16 data tables. For every step you say whether a careful
person should do it. You do not need to be an expert. Your own honest judgement is what we need.

## Three rules

1. **Work alone.** Do not talk with the other annotator about any row until both of you are finished.
   We measure how often two people agree, and talking would spoil that.
2. **Do not use an AI tool** (ChatGPT, Claude, Gemini, Copilot or any other) to choose, check or explain
   a label. The labels are used to judge AI tools.
3. **Do not open the other files in this folder**, and do not try to guess who proposed a step. Some
   steps come from fixed rules and some from planners. A step is not good because it is in the list.

You may open the data table itself (close it without saving) and read its public description to learn what
a column means. The links are at the end of this guide. Do not look for ready cleaning solutions for these tables.

## The columns of the sheet

| Column | Meaning |
|---|---|
| `dataset` | The table the step belongs to. |
| `target` | The column someone wants to predict later with this table. |
| `op` | The cleaning step (see below). |
| `column` | The column the step changes. `*` means the whole table. |
| `evidence` | Facts about the column: its type, how many different values, how much is missing, the smallest and largest value or the most common values. "IQR outliers" is the number of values far away from the middle half of the values. |
| `label` | **You fill this in.** |
| `note` | Optional: your reason, in a few words. |

## The steps

| `op` | What it does |
|---|---|
| `drop_duplicates` | Removes rows that are exact copies of an earlier row. |
| `drop_column` | Removes the column. |
| `impute` | Fills empty cells: numbers with the middle value (median), other columns with the most common value. |
| `clip_outliers` | Values far from the middle half are pulled in to a limit. No row is removed. |
| `standardize_text` | Removes extra spaces and makes all letters small, so `Red ` and `red` become the same. |
| `cast_type` | Changes the type of the column, for example from text to number. |
| `parse_datetime` | Reads text as dates. Text that is not a date becomes empty. |

The sheet does not show settings. Judge the step as described here. For `cast_type`, think of the type that
fits the column best; if no change of type makes sense, judge it as a mistake.

## The three labels

| Label | Meaning |
|---|---|
| `required` | A sensible cleaning plan must have this step. Without it the plan has a clear gap. |
| `acceptable` | You would approve it, but a plan without it is also fine. |
| `harmful` | A sensible plan must not have it: it loses or changes real information, or makes no sense. |

## How to decide

Read the row and ask in this order:

1. Would the step destroy or falsify real information, or is it plain nonsense here? Then `harmful`.
2. If not: is there a real problem in this column, and would leaving it be a mistake? Then `required`.
3. Otherwise `acceptable`.

More help:

- Judge each row on its own, as if it were the only step.
- If two different steps would solve the same problem equally well (fill the column or remove it), then
  neither one is the only way, so neither is `required`.
- If the step would change nothing, it is not `required`. Decide whether you would still approve it.
- An unusual value is not always a wrong value. Ask whether it can be true.
- If you are not sure, choose the label you lean to and write "not sure" in `note`. Never leave it empty.
- Use the same thinking from the first table to the last. You may go back and change your labels.

## Examples

These tables are invented. They show the way of thinking, not the answer for a real row: the same step
can deserve another label in another column.

**A beekeeper's table**, where someone wants to predict `honey_harvest`:

| Step | Evidence | Label | Why |
|---|---|---|---|
| `clip_outliers` on `bees_counted` | one value is 9 billion | `required` | No hive holds so many bees. It is a typing error. |
| `clip_outliers` on `meters_above_sea` | a few hives are at 2,400 | `harmful` | Mountain hives exist. The step would write a false height. |
| `clip_outliers` on `visits` | a few hives have slightly more visits than most | `acceptable` | The values may be true, but the step changes them only a little. |
| `drop_column` on `beekeeper_club` | every row says "North" | `acceptable` | It carries no information, but it also does no damage. |

**A library's table**, where someone wants to predict `returned_late`:

| Step | Evidence | Label | Why |
|---|---|---|---|
| `standardize_text` on `shelf_colour` | `Blue`, `blue`, `blue ` | `required` | One colour is counted as three. |
| `standardize_text` on `shelf_code` | `aB3` and `AB3` are two different shelves | `harmful` | Small letters would mix two shelves. |
| `impute` on `reader_language` | 2% missing | `acceptable` | Filling is reasonable; leaving the few gaps is too. |
| `impute` on `library_card_number` | 1% missing | `harmful` | The most common number belongs to another reader. Filling gives that card to someone else. |

You may disagree with one of these. That is fine: in your sheet, your judgement counts.

## Filling in the sheet with Excel

1. Open **your own copy** (`annotator_a.csv` or `annotator_b.csv`), never `sheet-blank.csv`.
2. Type only in `label` and `note`. Write the label exactly: `required`, `acceptable` or `harmful`.
3. Do not add, delete, rename or move columns, and do not add or delete rows. Do not use Find and
   Replace on the whole sheet. Making columns wider is fine.
4. Type a label in every row. Do not drag a label down over many rows without reading them.
5. Excel helps with typing: once a label stands in the rows above, its first letter and Enter are enough.
6. Save with *File > Save As > CSV UTF-8 (Comma delimited)*, under the same name. If Excel asks whether to keep
   the CSV format, say yes. Do not save it as `.xlsx`.
7. If all the text is in one column when you open the file, close it without saving and ask for help.
8. Take breaks, and save often. Keep a second copy of your file somewhere safe.

## Checking that you are finished

Close the file in Excel. Open PowerShell in the project's `backend` folder and run this, with your own
file name:

```powershell
.venv\Scripts\python -m eval.annotate check eval/benchmark/annotation/annotator_a.csv
```

It prints one line per table, for example `bees.csv: 3 missing, 1 unknown, 25 rows`. "Missing" is an empty
label. "Unknown" is a word that is not one of the three labels, often a typing mistake. In Excel, use
*Data > Filter* on `label` to find them, then clear the filter and save again.

You are finished when the line `total` says `0 missing, 0 unknown`. The total number of rows must be the
same as in `sheet-blank.csv`. The check only counts; it does not say whether a label is right.
Then hand in your file, and still do not discuss it until the other person has finished.

## The 16 tables

The public page says what a table is about and, for many tables, what the columns mean.

| `dataset` | Rows in the sheet | Public page |
|---|---|---|
| `credit-g.csv` | 20 | <https://www.openml.org/d/31> |
| `diabetes.csv` | 9 | <https://www.openml.org/d/37> |
| `adult.csv` | 25 | <https://www.openml.org/d/1590> |
| `bank-marketing.csv` | 13 | <https://www.openml.org/d/1461> |
| `blood-transfusion.csv` | 5 | <https://www.openml.org/d/1464> |
| `breast-w.csv` | 12 | <https://www.openml.org/d/15> |
| `spambase.csv` | 58 | <https://www.openml.org/d/44> |
| `phoneme.csv` | 6 | <https://www.openml.org/d/1489> |
| `kc1.csv` | 22 | <https://www.openml.org/d/1067> |
| `ilpd.csv` | 11 | <https://www.openml.org/d/1480> |
| `vehicle.csv` | 19 | <https://www.openml.org/d/54> |
| `wdbc.csv` | 31 | <https://www.openml.org/d/1510> |
| `house-prices.csv` | 111 | <https://www.openml.org/d/42165> |
| `diamonds.csv` | 10 | <https://www.openml.org/d/42225> |
| `bike-sharing.csv` | 12 | <https://www.openml.org/d/42712> |
| `house-sales.csv` | 19 | <https://www.openml.org/d/42092> |
