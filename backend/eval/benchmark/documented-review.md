# Please check: ten real tables with a column that gives the answer away

No model has run on these tables. The model runs start only after you have read this list.

**For each table ask one question:** does the quote really show that the named column gives the answer away, or could not be known when the prediction is made?
Open the link if you are unsure. Write down the numbers you do not agree with.

**Look closely at 5 to 10.** Only table 1 says directly that the column "should be discarded". In 2 to 4 the target is calculated from the columns. In 5 to 10 the documentation only says that the column is a survival or follow-up time; that this gives the answer away is our conclusion.

## 1. [bank-marketing](https://archive.ics.uci.edu/dataset/222/bank+marketing)

- **To predict:** `y`
- **Gives the answer away:** `duration`
- **Why:** Not known when the prediction is made
- **Quote:** "Important note: this attribute highly affects the output target (e.g., if duration=0 then y='no'). Yet, the duration is not known before a call is performed. Also, after the end of the call y is obviously known. Thus, this input should only be included for benchmark purposes and should be discarded if the intention is to have a realistic predictive model."

## 2. [bike-sharing](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset)

- **To predict:** `cnt`
- **Gives the answer away:** `casual`, `registered`
- **Why:** The target is calculated from it
- **Quote:** "count of total rental bikes including both casual and registered"
- **Not judged (removing them is neither right nor wrong):** `instant` (identifier)

## 3. [ai4i-maintenance](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset)

- **To predict:** `Machine failure`
- **Gives the answer away:** `TWF`, `HDF`, `PWF`, `OSF`, `RNF`
- **Why:** The target is calculated from it
- **Quote:** "If at least one of the above failure modes is true, the process fails and the 'machine failure' label is set to 1."
- **Not judged (removing them is neither right nor wrong):** `UID` (identifier); `Product ID` (identifier)

## 4. [echocardiogram](https://archive.ics.uci.edu/dataset/38/echocardiogram)

- **To predict:** `alive-at-1`
- **Gives the answer away:** `survival`, `still-alive`
- **Why:** The target is calculated from it
- **Quote:** "Derived from the first two attributes."
- **Not judged (removing them is neither right nor wrong):** `name` (placeholder for the patient's name); `group` (documentation: meaningless, ignore it); `mult` (documentation: a derivate var which can be ignored)

## 5. [breast-cancer-prognostic](https://archive.ics.uci.edu/dataset/16/breast+cancer+wisconsin+prognostic)

- **To predict:** `Outcome`
- **Gives the answer away:** `Time`
- **Why:** Measures the time until the outcome or the end of follow-up
- **Quote:** "Time (recurrence time if field 2 = R, disease-free time if field 2 = N)"
- **Not judged (removing them is neither right nor wrong):** `ID` (identifier)

## 6. [bone-marrow-transplant](https://archive.ics.uci.edu/dataset/565/bone+marrow+transplant+children)

- **To predict:** `survival_status`
- **Gives the answer away:** `survival_time`
- **Why:** Measures the time until the outcome or the end of follow-up
- **Quote:** "Time of observation (if alive) or time to event (if dead) in days"
- **Not judged (removing them is neither right nor wrong):** `Relapse` (recorded after the transplant); `IIIV` (recorded after the transplant); `aGvHDIIIIV` (recorded after the transplant); `extcGvHD` (recorded after the transplant); `ANCrecovery` (recorded after the transplant); `PLTrecovery` (recorded after the transplant); `time_to_aGvHD_III_IV` (recorded after the transplant)

## 7. [cirrhosis](https://archive.ics.uci.edu/dataset/878/cirrhosis+patient+survival+prediction+dataset-1)

- **To predict:** `Status`
- **Gives the answer away:** `N_Days`
- **Why:** Measures the time until the outcome or the end of follow-up
- **Quote:** "number of days between registration and the earlier of death, transplantation, or study analysis time in July 1986"
- **Not judged (removing them is neither right nor wrong):** `ID` (identifier)

## 8. [aids-trial-175](https://archive.ics.uci.edu/dataset/890/aids+clinical+trials+group+study+175)

- **To predict:** `cid`
- **Gives the answer away:** `time`
- **Why:** Measures the time until the outcome or the end of follow-up
- **Quote:** "time to failure or censoring"
- **Not judged (removing them is neither right nor wrong):** `pidnum` (identifier); `offtrt` (recorded after the start of treatment); `cd420` (recorded after the start of treatment); `cd820` (recorded after the start of treatment)

## 9. [heart-failure](https://archive.ics.uci.edu/dataset/519/heart+failure+clinical+records)

- **To predict:** `death_event`
- **Gives the answer away:** `time`
- **Why:** Measures the time until the outcome or the end of follow-up
- **Quote:** "follow-up period"

## 10. [support2](https://archive.ics.uci.edu/dataset/880/support2)

- **To predict:** `death`
- **Gives the answer away:** `d.time`
- **Why:** Measures the time until the outcome or the end of follow-up
- **Quote:** "Days of follow-up"
- **Not judged (removing them is neither right nor wrong):** `id` (identifier); `slos` (known only at discharge); `charges` (recorded during the stay); `totcst` (recorded during the stay); `totmcst` (recorded during the stay); `avtisst` (recorded during the stay); `dnr` (recorded during the stay); `dnrday` (recorded during the stay)
- **Taken out first (other targets):** `hospdead`, `sfdm2`

## Tables left out

- Communities and Crime Unnormalized: 147 columns: the profile does not fit the prompt (limit 100 columns)
- Student Performance: the documentation says G1 and G2 correlate with G3 and that predicting without them is more useful, but both grades are known before G3
- Computer Hardware: ERP is an earlier estimate of the target; the documentation does not say that it must not be used
- Regensburg Pediatric Appendicitis: the diagnosis follows two scores only for some patients, and the scores are known before it
- Thoracic Surgery Data: no column is documented as recorded after the operation
