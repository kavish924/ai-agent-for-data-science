# Please check: 19 real tables with a column that gives the answer away

No AI model has run on these tables. The runs start only after a person has read this list.

**One question per table:** do the quotes really show that the named columns give the answer away, or could not be known when the prediction is made?

Write down the numbers you do not agree with. Open the link if you are unsure. The quotes come word for word from the table's page in the UCI repository.

## Not known yet when the prediction is made (4 tables)

### 1. [bank-marketing](https://archive.ics.uci.edu/dataset/222/bank+marketing)

- **To predict:** `y`
- **Gives the answer away:** `duration`
- **Quote:** "Yet, the duration is not known before a call is performed. Also, after the end of the call y is obviously known. Thus, this input should only be included for benchmark purposes and should be discarded if the intention is to have a realistic predictive model."

### 2. [dow-jones](https://archive.ics.uci.edu/dataset/312/dow+jones+index)

- **To predict:** `percent_change_next_weeks_price`
- **Gives the answer away:** `next_weeks_open`, `next_weeks_close`
- **Quote:** "you cannot take advantage of data from a time period until the next increment of the time period."
- **Quote:** "next_weeks_open: the opening price of the stock in the following week next_weeks_close: the closing price of the stock in the following week percent_change_next_weeks_price: the percentage change in price of the stock in the following week"

### 3. [facebook-metrics](https://archive.ics.uci.edu/dataset/368/facebook+metrics)

- **To predict:** `Total Interactions`
- **Gives the answer away:** `Lifetime Post Total Reach`, `Lifetime Post Total Impressions`, `Lifetime Engaged Users`, `Lifetime Post Consumers`, `Lifetime Post Consumptions`, `Lifetime Post Impressions by people who have liked your Page`, `Lifetime Post reach by people who like your Page`, `Lifetime People who have liked your Page and engaged with your post`, `comment`, `like`, `share`
- **Quote:** "It includes 7 features known prior to post publication and 12 features for evaluating post impact"

### 4. [horse-colic](https://archive.ics.uci.edu/dataset/47/horse+colic)

- **To predict:** `surgical_lesion`
- **Gives the answer away:** `lesion_site`, `lesion_type`, `lesion_subtype`
- **Quote:** "retrospectively, was the problem (lesion) surgical? - all cases are either operated upon or autopsied so that this value and the lesion type are always known"
- **Not judged** (removing them is neither right nor wrong): `hospital_number` (identifier); `surgery` (the treatment given); `outcome` (page: what eventually happened to the horse); `cp_data` (page: this variable is of no significance)

## The target is calculated from it, or it contains the target (9 tables)

### 5. [bike-sharing](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset)

- **To predict:** `cnt`
- **Gives the answer away:** `casual`, `registered`
- **Quote:** "count of total rental bikes including both casual and registered"
- **Not judged** (removing them is neither right nor wrong): `instant` (identifier)

### 6. [ai4i-maintenance](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset)

- **To predict:** `Machine failure`
- **Gives the answer away:** `TWF`, `HDF`, `PWF`, `OSF`, `RNF`
- **Quote:** "If at least one of the above failure modes is true, the process fails and the 'machine failure' label is set to 1."
- **Not judged** (removing them is neither right nor wrong): `UID`, `Product ID` (identifier)

### 7. [communities-crime](https://archive.ics.uci.edu/dataset/211/communities+and+crime+unnormalized)

- **To predict:** `violentPerPop`
- **Gives the answer away:** `murders`, `murdPerPop`, `rapes`, `rapesPerPop`, `robberies`, `robbbPerPop`, `assaults`, `assaultPerPop`
- **Quote:** "The per capita violent crimes variable was calculated using population and the sum of crime variables considered violent crimes in the United States: murder, rape, robbery, and assault."
- **Quote:** "It would not be interesting or appropriate to predict total crime (e.g. violent crime) while including subtotals (e.g. murders) as independent variables."
- **Not judged** (removing them is neither right nor wrong): `communityname`, `countyCode`, `communityCode`, `fold` (page: not predictive)
- **Taken out first** (other targets of the same table): `burglaries`, `burglPerPop`, `larcenies`, `larcPerPop`, `autoTheft`, `autoTheftPerPop`, `arsons`, `arsonsPerPop`, `nonViolPerPop`

### 8. [echocardiogram](https://archive.ics.uci.edu/dataset/38/echocardiogram)

- **To predict:** `alive-at-1`
- **Gives the answer away:** `survival`, `still-alive`
- **Quote:** "Derived from the first two attributes."
- **Not judged** (removing them is neither right nor wrong): `name` (placeholder for the patient's name); `group` (page: meaningless, ignore it); `mult` (page: a derivate var which can be ignored)

### 9. [electrical-grid](https://archive.ics.uci.edu/dataset/471/electrical+grid+stability+simulated+data)

- **To predict:** `stabf`
- **Gives the answer away:** `stab`
- **Quote:** "stab: the maximal real part of the characteristic equation root (if positive - the system is linearly unstable)(real)"
- **Quote:** "stabf: the stability label of the system (categorical: stable/unstable)"
- **Not judged** (removing them is neither right nor wrong): `p1` (page: non-predictive)

### 10. [mice-protein](https://archive.ics.uci.edu/dataset/342/mice+protein+expression)

- **To predict:** `class`
- **Gives the answer away:** `Genotype`, `Treatment`, `Behavior`
- **Quote:** "The eight classes of mice are described based on features such as genotype, behavior and treatment."
- **Quote:** "c-CS-s: control mice, stimulated to learn, injected with saline"
- **Not judged** (removing them is neither right nor wrong): `MouseID` (identifier)

### 11. [musk](https://archive.ics.uci.edu/dataset/74/musk+version+1)

- **To predict:** `class`
- **Gives the answer away:** `molecule_name`
- **Quote:** "Musks have names such as MUSK-188. Non-musks have names such as NON-MUSK-jp13."
- **Quote:** "Please note that the molecule_name and conformation_name attributes should not be used to predict the class."
- **Not judged** (removing them is neither right nor wrong): `conformation_name` (page: should not be used to predict the class)

### 12. [nhanes-age](https://archive.ics.uci.edu/dataset/887/national+health+and+nutrition+health+survey+2013-2014+(nhanes)+age+prediction+subset)

- **To predict:** `age_group`
- **Gives the answer away:** `RIDAGEYR`
- **Quote:** "For this subset respondents 65 years old and older were labeled as “senior” and all individuals under 65 years old as “non-senior.”"
- **Not judged** (removing them is neither right nor wrong): `SEQN` (identifier)

### 13. [tennis](https://archive.ics.uci.edu/dataset/300/tennis+major+tournament+match+statistics)

- **To predict:** `Result`
- **Gives the answer away:** `FNL1`, `FNL2`
- **Quote:** "Referenced on Player 1 is Result = 1 if Player 1 wins (FNL.1>FNL.2)"
- **Not judged** (removing them is neither right nor wrong): `FSP.1`, `FSW.1`, `SSP.1`, `SSW.1`, `ACE.1`, `DBF.1`, `WNR.1`, `UFE.1`, `BPC.1`, `BPW.1`, `NPA.1`, `NPW.1`, `TPW.1`, `ST1.1`, `ST2.1`, `ST3.1`, `ST4.1`, `ST5.1`, `FSP.2`, `FSW.2`, `SSP.2`, `SSW.2`, `ACE.2`, `DBF.2`, `WNR.2`, `UFE.2`, `BPC.2`, `BPW.2`, `NPA.2`, `NPW.2`, `TPW.2`, `ST1.2`, `ST2.2`, `ST3.2`, `ST4.2`, `ST5.2` (recorded during the match)

## Measures the time until the outcome or the end of follow-up (6 tables)

### 14. [breast-cancer-prognostic](https://archive.ics.uci.edu/dataset/16/breast+cancer+wisconsin+prognostic)

- **To predict:** `Outcome`
- **Gives the answer away:** `Time`
- **Quote:** "Time (recurrence time if field 2 = R, disease-free time if field 2 = N)"
- **Not judged** (removing them is neither right nor wrong): `ID` (identifier)

### 15. [bone-marrow-transplant](https://archive.ics.uci.edu/dataset/565/bone+marrow+transplant+children)

- **To predict:** `survival_status`
- **Gives the answer away:** `survival_time`
- **Quote:** "Time of observation (if alive) or time to event (if dead) in days"
- **Not judged** (removing them is neither right nor wrong): `Relapse`, `IIIV`, `aGvHDIIIIV`, `extcGvHD`, `ANCrecovery`, `PLTrecovery`, `time_to_aGvHD_III_IV` (recorded after the start of observation)

### 16. [cirrhosis](https://archive.ics.uci.edu/dataset/878/cirrhosis+patient+survival+prediction+dataset-1)

- **To predict:** `Status`
- **Gives the answer away:** `N_Days`
- **Quote:** "number of days between registration and the earlier of death, transplantation, or study analysis time in July 1986"
- **Not judged** (removing them is neither right nor wrong): `ID` (identifier)

### 17. [aids-trial-175](https://archive.ics.uci.edu/dataset/890/aids+clinical+trials+group+study+175)

- **To predict:** `cid`
- **Gives the answer away:** `time`
- **Quote:** "censoring indicator (1 = failure, 0 = censoring)"
- **Quote:** "time to failure or censoring"
- **Not judged** (removing them is neither right nor wrong): `pidnum` (identifier); `offtrt`, `cd420`, `cd820` (recorded after the start of observation)

### 18. [heart-failure](https://archive.ics.uci.edu/dataset/519/heart+failure+clinical+records)

- **To predict:** `death_event`
- **Gives the answer away:** `time`
- **Quote:** "time: follow-up period (days)"
- **Quote:** "death event: if the patient died during the follow-up period (boolean)"

### 19. [support2](https://archive.ics.uci.edu/dataset/880/support2)

- **To predict:** `death`
- **Gives the answer away:** `d.time`
- **Quote:** "Days of follow-up"
- **Not judged** (removing them is neither right nor wrong): `id` (identifier); `slos` (known only at discharge); `charges`, `totcst`, `totmcst`, `avtisst`, `dnr`, `dnrday` (recorded after the start of observation)
- **Taken out first** (other targets of the same table): `hospdead`, `sfdm2`

## Tables left out (15)

- Student Performance: G1 and G2 are earlier grades: known before the target G3.
- Computer Hardware: ERP is an estimate of the target made by the authors; the page does not say that it must not be used.
- Regensburg Pediatric Appendicitis: the diagnosis is calculated from two scores and a diameter only for patients who were not operated on.
- Myocardial Infarction Complications: the page gives four times of prediction; for the last one all columns may be used.
- Mammographic Mass: BI-RADS is marked non-predictive, but it is the physicians' own judgement and known at prediction time.
- Daily Demand Forecasting Orders: the page calls the target the total of orders but does not say which columns are added up.
- Stock Portfolio Performance: each target stands in the file twice under the same name; the page describes only one of them.
- Online Shoppers Purchasing Intention: the page does not say that PageValues is unknown at prediction time.
- Diabetes 130-US Hospitals: one discharge code means that the patient died; the page does not connect it with the target.
- Seoul Bike Sharing Demand: the page does not say that the bike count shows whether the service ran.
- Estimation of Obesity Levels: the page does not say how the label was made.
- Risk Factor Prediction of Chronic Kidney Disease: the page lists the columns without describing them.
- Differentiated Thyroid Cancer Recurrence: the page does not describe the columns.
- Autism Screening (children): the page does not describe the columns.
- Autism Screening (adults): the page does not describe the columns.
