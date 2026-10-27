# Econ 430 Project 1: California ghost-gun county panel

Read this file first. It is the handoff from the planning sessions (Claude in Cowork). It holds the decisions already made and the spec for the first build task.

## Context

- **Course:** Econ 430 (Advanced Econometrics, UCLA, Dr. Rojas), Project 1. Group paper, **due Oct 30, 2026**, submitted as a PDF with well-documented Python code. The rubric (150 points) weights data analysis, model selection, diagnostics, bootstrap and Monte Carlo work. It does not reward statistical significance as such.
- **Research question:** did California's 2022 ghost-gun reforms (AB 1621, effective Jun 30, 2022, plus the federal ATF frame-or-receiver rule, effective Aug 24, 2022) reduce ghost guns' share of recovered crime guns, and did offenders substitute toward serialized guns?
- **Unit:** county × month, 58 California counties.
- **Main outcome:** ghost-gun share of crime guns. Model it as a count with an offset: ghost guns G with log(all crime guns S) as the offset, so the model is about the share. Do **not** use ghost guns per capita as the main outcome, because it mostly measures police effort.

### Decisions already made (apply them in later notebooks, not in this build task)

1. **Main design:** dose-response event study. Dose = county ghost share measured on **Jan 2019 – Dec 2020**. Estimate on **Jan 2021 – Dec 2024**, keeping the dose window out of the estimation sample. Simulation showed that using the same window for both creates a mechanical negative bias.
2. **Estimator:** Poisson pseudo-maximum likelihood (PPML) with county and month fixed effects, plus county-specific linear trends. Overdispersion does not bias PPML. Negative binomial with county dummies is a robustness check only.
3. **Inference:** county-clustered SEs are about 20–40% too small in simulation, because Los Angeles and San Bernardino dominate. Always also report a wild/score cluster bootstrap (2,000+ draws) and a permutation test of the dose across counties.
4. **Robustness:** NB2 with county dummies; fractional logit on the share; a two-period collapse (one row per county, HC3); leave out LA, then San Bernardino; placebo with the treatment date moved to Jul 2021.
5. **Secondary designs:**
   - substitution: serialized guns as the outcome; likely underpowered;
   - local ordinances (San Diego city Oct 23, 2021; San Diego County ordinance passed Jan 11, 2022; Oakland ≈ Jan 2022): sample ends Jun 2022; expect a null.
6. **Bad controls:** concurrent crime rates, firearm deaths and arrests are partly outcomes. Use only pre-2022 averages or lags.
7. **Suppression:** CA DOJ suppresses counts below 10. This is censoring, not overdispersion. Never fill suppressed cells with 0.

`power_sim/` holds the Monte Carlo power simulations behind these decisions:

- `sim.py`: data-generating process plus a PPML fit;
- `run.py`: power table;
- `split.py`: split-window dose check.

Reuse them for the rubric's Monte Carlo section once they are calibrated to the real panel.

## Task 1 (this task): `notebooks/01_build_panel.ipynb`

> **Status (Oct 24, 2026): done and deliberately slimmed. The scope decided with the user overrides the spec below.**
>
> **What the notebook does.** It is self-contained, pandas only, with no `src/` module. It does four things:
> 1. normalizes county names and dates;
> 2. left-joins ghost guns, LAUS and Blueprint onto the 58 × month spine (Jan 2010 – Jun 2025, taken from the ghost file);
> 3. runs join-completeness checks (row count, uniqueness, an anti-join per source, totals preserved);
> 4. derives `non_ghost`, `ghost_share` and `covid_period`.
>
> **Outputs.** Only `data/processed/panel_county_month.{parquet,csv}` and the missingness figure. The data dictionary is a markdown cell.
>
> **Intentionally cut; do not re-add without asking:**
> - interim files;
> - the dictionary CSV;
> - sha256 checks and the Step 0 profile;
> - suppression flag columns (the file has no suppression; one assert checks this);
> - the DOJ annual-total comparison;
> - LAUS rate-tolerance and rate-range checks;
> - the Blueprint Dec 8 cross-check and gap flags;
> - tier variables beyond `covid_tier` and `share_purple`;
> - the coverage table and `describe()`.
>
> **About the ghost file.** It has `ghost` and `crime_guns_total` but no serialized/unserialized split, so `non_ghost` is **not** "serialized". Its "No County Data Available" rows are dropped.
>
> **Added Oct 26, 2026 (at the user's request):**
> - **`population`:** annual, taken from the ghost file.
> - **A fourth source: CA DOJ Crimes and Clearances, monthly by agency** (`data/raw/ca_doj_crimes/`).
>   - Counts `homicide`, `violent` and `property`, summed to county-month with `sum(min_count=1)`.
>   - Derived columns: `crime_total` and four rates per 100k per month (`homicide_rate`, `violent_rate`, `property_rate`, `crime_rate`).
>   - The file is unsuppressed and complete. One agency-month is unreported: Tracy, Dec 2021.
> - **Sources rejected:**
>   - CDPH death records: they suppress county-month homicide counts of 1–10, about 43% of cells.
>   - FBI CDE: it covers only 22–35% of CA's population in 2021.

Build one tidy county-month table from three sources. Clean county names and dates so the sources join, aggregate each source to county-month, join everything onto a full spine, and validate.

### Outputs

| File | What |
|---|---|
| `data/interim/ghost_guns_county_month.parquet` | Ghost-gun counts, tidy |
| `data/interim/laus_county_month.parquet` | Unemployment, tidy |
| `data/interim/covid_tier_county_month.parquet` | COVID tier, monthly |
| `data/processed/panel_county_month.parquet` (+ `.csv`) | The joined panel |
| `data/processed/panel_dictionary.csv` | column, dtype, source, unit, description |
| `outputs/figures/missingness_by_year.png` | Missingness by column and year |

If `pyarrow` won't install on this machine (Windows on ARM), write CSV only and say so.

### Keys (every source must end up with exactly these)

- `county_fips`: string, 5 characters, e.g. `"06037"`.
- `county_name`: the canonical name from `data/reference/ca_counties.csv`, e.g. `"Los Angeles"`, with no "County" suffix.
- `month`: `pandas.Timestamp`, the first day of the month.
- `ym`: string `"YYYY-MM"`.

`data/reference/ca_counties.csv` holds the 58 counties and their FIPS codes. It has already been checked against the LAUS names. Do not regenerate it.

### Spine and joins

- Spine = all 58 counties × every month from the ghost-gun data's first month to its last. Take the range from the file; it is expected to run from about Jan 2013 to Dec 2025.
- **Left-join** every source onto the spine. Never use an inner join, and never drop a county.
- The final table must be unique on (`county_fips`, `month`) and have exactly 58 × n_months rows. Assert both.

### County-name normalization: `normalize_county(raw) -> county_name | None`

Put this in `src/build.py`. Apply it to every source.

1. Convert to `str`, apply Unicode NFKC, and strip.
2. Remove trailing footnote markers with `re.sub(r"[\*\^†‡#]+$", "", s)`. The Blueprint files contain `Alameda*`, `Yuba^`, `Yuba**`.
3. Remove a trailing `" County"` (case-insensitive) and a leading `"County of "`.
4. Collapse internal whitespace.
5. Match case-insensitively against the reference names. Return `None` for statewide rows (`CA`, `California`, `Statewide`, `Total`, `State of California`).
6. Any other unmatched value must **raise** an error that lists every unmatched string. Add aliases to an explicit `ALIASES` dict only when one actually occurs, and print each alias used.
7. After normalizing, assert that each source covers all 58 counties.

### Dates

Parse with explicit `format=` strings; never rely on format inference. Each source's format is listed below.

### Source 1: ghost guns (`data/raw/ghost_guns/`)

The group will put the county-month file here; its schema is not yet known.

- **Step 0:** load the file, print its columns, dtypes, the first rows, the distinct values in the county and date columns, and every non-numeric value in the count columns. **Stop and ask the user to confirm the column mapping** before continuing.
- **Target columns:** `ghost` (ghost guns / privately made firearms), `unserialized` (all unserialized, which normally *includes* ghost guns), `serialized`, and `crime_guns_total`. Keep whichever of these the file has, and record the definitions in the dictionary.
  - If the file has "other unserialized" (excluding ghost guns) instead, compute `unserialized = ghost + other_unserialized` and keep both.
  - `crime_guns_total = serialized + unserialized`.
- **Suppression:**
  - For each count, add `{var}_suppressed` (bool) and set `{var}` to NaN when a value is blank, `"<10"`, `"*"`, `"S"`, or whatever marker the file uses.
  - Keep three states distinct: true zero, suppressed and missing.
  - **Never fill suppressed values with 0.**
- **Agency-level data:**
  - Aggregate to county with `sum(min_count=1)`.
  - If any component cell is suppressed, set `{var}_lower_bound = True` for that county-month.
- **Validation against CA DOJ statewide ghost-gun totals:** sum by year and print the % difference from both report vintages. Flag differences over 5%, and remember that suppression makes your sums lower bounds.

| Year | 2024 report | 2026 report |
|---|---|---|
| 2019 | 1,572 | n/a |
| 2020 | 5,490 | n/a |
| 2021 | 10,877 | 10,969 |
| 2022 | 10,098 | 10,194 |
| 2023 | 8,340 | 8,471 |
| 2024 | n/a | 8,345 |
| 2025 | n/a | 6,940 |

### Source 2: unemployment, `data/raw/edd_laus/edd_laus_ca_counties_monthly_1990-01_2026-09.csv`

This is CA EDD Local Area Unemployment Statistics, county rows only, Jan 1990 – Sep 2026. Provenance is in `data/raw/SOURCES.md`.

- **Columns:** `Area Name` (e.g. `"Alameda County"`), `Area Type` (all `County`), `Year`, `Month` (month name), `Date_Numeric` (`"%m/%Y"`, e.g. `"01/1990"`), `seasonally_adjusted_y_n_`, `Status`, `Labor Force`, `Employment`, `Unemployment`, `Unemployment Rate` (percent), `Benchmark` (2025 for every row).
- **Filters:**
  - Keep `seasonally_adjusted_y_n_ == "N"`. Los Angeles County also has 440 seasonally adjusted rows; drop them, or LA will be duplicated.
  - Parse `month` from `Date_Numeric` with `format="%m/%Y"`.
- **Rename:**
  - `labor_force`, `employment`, `unemployed`, `unemp_rate`;
  - `laus_status` (`Final`/`Preliminary`);
  - `laus_preliminary` (bool; only Sep 2026 is preliminary).
- **Checks:**
  - unique (county, month);
  - 58 counties in every month;
  - no blank rates;
  - `100 * unemployed / labor_force` within 0.15 of `unemp_rate`;
  - rates between 0 and 50.

### Source 3: COVID Blueprint tiers, `data/raw/cdph_blueprint/cdph_blueprint_tiers_archive.zip`

This is the CDPH "Blueprint for a Safer Economy" archive: weekly county tier assignments, Aug 31, 2020 to Jun 8, 2021, with the program retired on Jun 15, 2021. The rules below were tested against every file in the ZIP.

**Files to use**
- Use `blueprint-data-chart-*.csv` and `county-tiers-and-metrics-12-08-20.csv`.
- Skip `tier-status-current-previous-12-08-20.csv` (a duplicate of Dec 8; use it as a cross-check) and `datapackage.json`.

**Assignment date** comes from the filename: regex `(\d{1,2})-(\d{1,2})-(\d{2,4})\.csv$`, read as month-day-year, with 2-digit years meaning 20YY. Filenames mix `06-08-21`, `9-8-2020` and `10-13-2020`.

**Reading the files**
- The header is row 0.
- The county column is the first column. It is called `County`, except `Location` in `blueprint-data-chart-11-16-20.csv`.
- Some files have a statewide `CA` row; drop it.
- Read with `encoding="utf-8-sig"`. Some header cells contain embedded newlines.

**Finding the tier column:** lowercase each header and collapse its whitespace. Take the **first** header that matches these patterns, tried in priority order:
1. `final tier`
2. `updated tier assignment`
3. `updated overall tier status`
4. `^tier assignment 9/15`

This picks the right column in all 39 files that have one. In the 12-01-20 file it correctly picks "Final Tier Assignment on 12/01" over "Tier Assignment on 11/28".

**Special cases**
- `blueprint-data-chart-8-31-2020.csv` has **no** tier column. Take the Aug 31, 2020 tiers from the 9-8-2020 file's column `Previous Tier Status, 08 31 2020 Assessment`.
- Extra mid-week assessments are dated 11-28-2020 and 12-01-20. Keep them; they record real tier changes.
- No files exist for Sep 22, 2020 or Feb 23, 2021. Forward-fill, and add `tier_imputed_gap` flags to the daily series.

**Tier values** must be in {1, 2, 3, 4} (assert this). They mean:

| Code | Tier | Colour |
|---|---|---|
| 1 | Widespread | purple |
| 2 | Substantial | red |
| 3 | Moderate | orange |
| 4 | Minimal | yellow |

**Daily series:** a step function from 2020-08-31 to 2021-06-14, with each assignment holding until the next one.

**Monthly variables**
- `blueprint_days`: days in the month under the Blueprint.
- `tier_mostdays`: the tier with the most days; break ties toward the more restrictive (lower) code.
- `tier_most_restrictive`: the minimum code in the month.
- `days_purple` and `share_purple` (purple days ÷ days in the month).
- `tier_mean_dayweighted`: the day-weighted mean code.
- `covid_tier`: ordered `pd.Categorical`, categories `["none","purple","red","orange","yellow"]`, from `tier_mostdays`. Use `"none"` when `blueprint_days < 15` (Aug 2020, Jun 2021 and every month outside the program).
- `covid_period`: ordered categorical:
  - `pre_covid` (≤ 2020-02);
  - `stay_home_2020` (2020-03 to 2020-08);
  - `blueprint` (2020-09 to 2021-06);
  - `post_blueprint` (≥ 2021-07).

  The Dec 2020 – Jan 2021 Regional Stay-at-Home Order is not in these files; record that in the dictionary.

**Sanity checks from the planning run** (assert them):
- Los Angeles: tier 1 through the 2021-03-09 file, 2 at 03-16, 3 at 03-30, 4 at 05-04.
- San Francisco: 4 at 10-21-20, back to 1 at 11-28-20.
- Every file has all 58 counties.

### Validation section of the notebook

- Row count and key uniqueness.
- Coverage table: counties × months non-missing, for each variable.
- Missingness by column and year: the figure, plus a table.
- Print the share of suppressed ghost-gun cells by year.
- Summary statistics for every numeric column.

### Engineering requirements

- Reusable logic (normalization, parsers, checks) goes in `src/build.py` with docstrings. The notebook contains narrative markdown, function calls and visible check output.
- Use paths relative to the project root via `pathlib`; the notebook must work when launched from `notebooks/`.
- Write `requirements.txt` with pinned versions: pandas, numpy, pyarrow (optional), matplotlib, missingno, jupyter, nbconvert. Record the Python version.
- **Done means:**
  - `jupyter nbconvert --to notebook --execute --inplace notebooks/01_build_panel.ipynb` runs cleanly from a fresh kernel;
  - every `assert` passes;
  - outputs are written.
- Run `git init` in this folder if it isn't a repo, and commit raw data, `src/`, notebooks and outputs. Add `.ipynb_checkpoints/` and `__pycache__/` to `.gitignore`.
- **Never modify anything under `data/raw/`.** Verify the checksums in `data/raw/SOURCES.md` at the top of the notebook.
- This folder lives inside an Obsidian vault (`MQE materials/_data/`). Do not touch anything outside `econ430-ghost-guns/`.

## Policy flags: `notebooks/01b_policy_flags.ipynb` (done Oct 24, 2026)

- **Input and output:** reads `panel_county_month.csv` and writes `data/processed/panel_county_month_flags.{parquet,csv}`.
- **Flags:** 9 indicators, each 0/1. A flag is 1 if the policy was in force on any day of the month.
- **Citations:** in the notebook's first markdown cell, with the date and county choices.
- **Code:** one `match` statement.
- **Collinearity:** `bruen` and `ab1621` are identical at the monthly level.

## EDA: `notebooks/02_eda.ipynb` (done Oct 25, 2026)

**Sections** (code in the lecture notebooks' style):
- **0. Data checks:** nulls, duplicates, completeness, logical consistency. All are asserted.
- **1. Univariate:**
  - summary with skew and kurtosis;
  - histograms and KDE;
  - QQ plots, pooled and within-county demeaned;
  - boxplots and a 1.5×IQR outlier table;
  - Jarque–Bera and Cullen–Frey;
  - a variance-to-mean overdispersion preview;
  - Box-Cox with LR tests on the LAUS variables.
- **2. Pairplots,** coloured by `ab1621`.
- **3. Stratified descriptives:** by NCHS 2013 urban–rural class (`data/raw/nchs/`), collapsed to large metro, medium/small metro and nonmetro.
- **4. Functional form:** RESET, B-splines and lowess on a pooled OLS of the share.
- **5. PPML identification checks:**
  - 176 rows with S = 0 in 2021–24;
  - 4 counties with G = 0 throughout (Alpine, Mariposa, Modoc, Sierra);
  - the dose distribution (12 counties have dose 0);
  - an offset check (Poisson slope on log S = 1.06);
  - a raw high- vs low-dose share trend plot.
- **6. Imputation:** a markdown note only, by decision. There is no suppression, and the `ghost_share` NaNs are undefined (S = 0), not missing.

- **7. Crime outcomes** (added Oct 26, for a separate crime regression on the indicators and controls):
  - summary, histograms, QQ plots, boxplots and outliers;
  - dispersion of homicide vs total crime;
  - Jarque–Bera, Cullen–Frey and Box-Cox;
  - a pairplot, urban–rural rates, statewide trends, and high- vs low-dose trends.

**Crime regression plan:**
- **Main crime outcome:** `crime_total`, as a count with a log(`population`) offset.
- **Homicide is secondary.** It is zero in 53% of county-months but close to Poisson (median within-county variance-to-mean ratio 1.1). Its problem is power, not dispersion.
- **Total crime** is very overdispersed (median ratio 9.8). That doesn't bias PPML; NB2 is the robustness check.
- **Crime is never a concurrent control** in the ghost-share model.

**Findings to carry into 03 and 04:**
- **Functional form:** controls enter in logs (Box-Cox λ ≈ 0), and RESET rejects the linear form.
- **Overdispersion:** strong. Los Angeles has a variance-to-mean ratio of 27.
- **Trends:** pre-trends differ by dose in 2021, and nonmetro counties are still trending up.

**ydata-profiling is skipped:** it requires Python <3.14 and pandas <3.

## Model specification: `notebooks/03_models.ipynb` (first pass, Oct 27, 2026)

**Setup:**
- **Unit:** county-month, 2019–24.
- **Weights:** the OLS models and the BIC/Cp search are weighted by **population share** (the user's choice; a quarterly version was tried first and dropped because 31% of cells were still zero). PPML is unweighted: the count model already weights by size.
- **Policy flags** are tested but always kept. `bruen` (= `ab1621`) and `vanderstok` (all 0) are dropped.

**Sections:**
- **VIF.**
- **Selection for each outcome (ghost share, violent rate):**
  - Boruta (unweighted, since `BorutaPy` takes no weights);
  - exhaustive BIC and Mallows' Cp over the controls, with the design variables forced in;
  - an evidence table per outcome.
- **Three models per outcome:** pooled WLS, county fixed-effects WLS and PPML, with:
  - a joint test of `ab1621` + `atf_rule`;
  - RESET (by hand, so weights and cluster SEs carry through; a squared-index Wald test for PPML);
  - Breusch–Pagan, White and Goldfeld–Quandt;
  - spread-level plots.

**Findings:**
- **2022 flags:** `ab1621` and `atf_rule` are nearly collinear (VIF 13 and 10); use the joint effect, or merge them.
- **Ghost share:**
  - RESET rejects every model, because the linear trend can't follow the 2019–21 surge. This points to the month fixed effects + dose design on 2021–24.
  - `log_pop` is implausible inside the fixed-effects models; drop it there.
- **Violent rate:** RESET passes, and the fixed effects matter a lot (adjusted R² 0.31 → 0.79).
- **Weights:** population-share weights over-correct the heteroskedasticity (Goldfeld–Quandt: weighted variance is larger in large counties), so keep clustered SEs.

**Final specification:** not yet chosen; the user decides after reviewing.

## Later notebooks (not part of this task)

- `02_eda.ipynb`: rubric part 2. Stratified descriptives by urban–rural code, Jarque–Bera and kernel densities, RESET and splines, outliers, imputation of suppressed cells (MICE, PMM, hot deck within the 0–9 range).
- `03_models.ipynb`: rubric part 3. Baseline, extended, flexible and categorical models; LASSO and Boruta on a pooled model without county fixed effects; AIC, BIC and Mallows' Cp; Vuong and Clarke tests.
- `04_diagnostics.ipynb`: rubric part 4. Cameron–Trivedi overdispersion test, Pearson χ²/df, Poisson vs NB likelihood-ratio test (halve the p-value), HC0–HC3, Moran's I, Chow and CUSUM tests, influence measures, bootstraps.
- `05_montecarlo.ipynb`: recalibrate `power_sim/` to the real panel.

### Reference dates for treatment indicators

| Event | Date | Source |
|---|---|---|
| AB 857 serial-number requirement | Jul 1, 2018 | CA DOJ ghost-gun report (2024) |
| San Diego city ENUF ordinance | Oct 23, 2021 | 10News |
| San Diego County ordinance passed | Jan 11, 2022 (confirm effective date) | NBC San Diego |
| Oakland ordinance | ≈ Jan 2022 (confirm) | Times-Herald |
| Bruen decision | Jun 23, 2022 | n/a |
| AB 1621, stage 1 (precursor parts, manufacturing equipment) | Jun 30, 2022 | CA DOJ bulletin 2022-DLE-17 |
| ATF frame-or-receiver rule effective | Aug 24, 2022 | Federal Register, Apr 26, 2022 |
| AB 1621, stage 2 (10-year prohibition for misdemeanor unserialized manufacturing) | Jan 1, 2023 | CA DOJ bulletin 2022-DLE-17 |
| AB 1621, stage 3 (possessing or transferring unserialized firearms illegal; one frame, receiver or precursor part per 30 days) | Jan 1, 2024 | CA DOJ bulletin 2022-DLE-17 |
| Polymer80 offline | by Aug 28, 2024 | The Trace |

Code Jun 2022 and Jan 2024 as **separate** indicators.
