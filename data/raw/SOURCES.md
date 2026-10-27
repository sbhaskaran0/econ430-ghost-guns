# Raw data sources

Files in `data/raw/` are never edited. Retrieved Oct 23, 2026.

## edd_laus/edd_laus_ca_counties_monthly_1990-01_2026-09.csv

- **Publisher:** California Employment Development Department (EDD), Local Area Unemployment Statistics (LAUS). Not seasonally adjusted, with the 2025 benchmark.
- **Dataset page:** https://data.ca.gov/dataset/local-area-unemployment-statistics-laus
- **Published file:** https://publish.data.ca.gov/dataset/59218446-5760-4683-b52e-f6210021840a/resource/b4bc4656-7866-420f-8d87-4eda4c9996ed/download/laborforceandunemployment_monthly_20261016.csv (resource last modified Oct 16, 2026).
- **How retrieved:** the data.ca.gov CKAN datastore API, `datastore_search` on resource `b4bc4656-7866-420f-8d87-4eda4c9996ed` with filter `{"Area Type": "County"}`.
  - The API returned 25,960 of 25,960 rows.
  - The rows were re-serialized to CSV with the source's column names and order; the internal `_id` column was dropped.
  - Rows are county-only: other area types (state, MSA, sub-county) were filtered out, and no other changes were made.
- **Coverage:** 58 counties, Jan 1990 – Sep 2026. Sep 2026 is Preliminary. Los Angeles County also has 440 seasonally adjusted rows (`seasonally_adjusted_y_n_ == "Y"`).
- **Size:** 2,018,370 bytes.
- **sha256:** `76dc8b73265eedeb03bc81b54aff2512236c725b109a18925ed45e9443f2ff7a`

## cdph_blueprint/cdph_blueprint_tiers_archive.zip

- **Publisher:** California Department of Public Health, "COVID-19 Blueprint for a Safer Economy Data Chart (ARCHIVED)".
- **Dataset pages:** https://data.chhs.ca.gov/dataset/covid-19-blueprint-for-a-safer-economy and https://www.lab.data.ca.gov/dataset/covid-19-blueprint-for-a-safer-economy-data-chart-archived
- **File:** "All resource data" ZIP, https://data.chhs.ca.gov/dataset/e19b8fba-7c04-495b-8e2f-90d041e1bb59/resource/738bc26e-1fc3-437e-82c6-e15cb81cd37b/download/covid-19-blueprint-for-a-safer-economy-1r7g_6ge.zip, downloaded unchanged.
- **Contents:** 41 CSVs plus `datapackage.json`. Weekly county tier assignments, Aug 31, 2020 – Jun 8, 2021. There are no files for Sep 22, 2020 or Feb 23, 2021.
- **Size:** 105,484 bytes.
- **sha256:** `bd40031c60cd2628cecc2453de4c852530c95b81af4789f93c835622197845e8`

## reference/ca_counties.csv (in `data/reference/`)

- **What:** the 58 California counties with 5-digit FIPS codes, built from the alphabetical county list (CA county FIPS = 06 + odd numbers 001–115 in alphabetical order).
- **Checks:** spot-checked against Census codes (Los Angeles 06037, San Diego 06073, Yuba 06115). Names match all 58 LAUS county names exactly once " County" is removed.
- **sha256:** `ac07a785aa4f28fd5c87a31641ca40a6df67a582a7b6ed91ad9ca4c60d6dfa16`

## ghost_guns/ca_ghost_guns_by_county_monthly-2026-10-23.csv

- **Publisher / URL:** TO FILL IN (group). The file was provided by the group on Oct 23, 2026, and copied here byte-for-byte.
- **Columns:** `county`, `year`, `year_month` (`%Y-%m-%d`, always the 1st), `total_crime_guns`, `ghost_guns`, `population`, `ghost_guns_per_100k`.
- **Coverage:** 58 counties, Jan 2010 – Jun 2025, complete (58 × 186 rows). There are also 186 rows for `"No County Data Available"` (202 crime guns, 0 ghost guns); notebook 01 drops them.
- **Suppression:** none. Counts of 1–9 appear, and the count columns have no markers or blanks.
- **Not used:** a companion annual file, `ca_ghost_guns_by_county-2026-10-23.csv` (2013–2024), was not added.
- **Size:** 469,988 bytes.
- **sha256:** `a358c9061f04d7712580ebebef1403ba6595e3da592830d4fba4bc9a19598f28`

## nchs/NCHSURCodes2013.xlsx

- **Publisher:** CDC National Center for Health Statistics, 2013 NCHS Urban–Rural Classification Scheme for Counties.
- **Dataset page:** https://www.cdc.gov/nchs/data-analysis-tools/urban-rural.html
- **File:** https://www.cdc.gov/nchs/data/data_acces_files/NCHSURCodes2013.xlsx, downloaded unchanged on Oct 25, 2026.
- **Columns:** `FIPS code` (integer, no leading zero), `State Abr.`, `County name`, `CBSA title`, `CBSA 2012 pop`, `County 2012 pop`, `2013 code`, `2006 code`, `1990-based code`.
- **Codes:** 1 large central metro, 2 large fringe metro, 3 medium metro, 4 small metro, 5 micropolitan, 6 noncore.
- **Coverage:** all US counties; 58 CA rows (8 / 8 / 13 / 8 / 8 / 13 counties in codes 1–6).
- **Size:** 179,663 bytes.
- **sha256:** `8713c90703a97a78b7857e04a7359574df4b0e028716ae4ab0f2c4d06ec36e26`

## ca_doj_crimes/crimes_and_clearances_with_arson_1985-2025_by_month.csv

- **Publisher:** California DOJ, Criminal Justice Statistics Center (CJSC), OpenJustice "Crimes and Clearances (including Arson)", monthly file.
- **Dataset page:** https://openjustice.doj.ca.gov/data (Crimes and Clearances → Monthly CSV).
- **File:** https://data-openjustice.doj.ca.gov/sites/default/files/dataset/2026-07/Crimes_and_Clearances_with_Arson-1985-2025_by%20month.csv, downloaded unchanged on Oct 26, 2026. The original name, `Crimes_and_Clearances_with_Arson-1985-2025_by month.csv`, was renamed to remove the space; the bytes are unchanged.
- **Contents:** one row per agency (`NCICCode`) × year × month, 1985–2025, all 58 counties. There are 71 count columns: offenses, clearances, arson and offense subtypes. Notebook 01 uses `Homicide_sum`, `Violent_sum` and `Property_sum`.
- **Notes:**
  - There is no suppression.
  - Agency-month values can be negative (UCR adjustments), but every county-month sum is non-negative.
  - 33 agency-months are blank (unreported); only one falls in 2010–2025: Tracy, Dec 2021.
  - From 2021, CA DOJ combines summary (SRS) and incident-based (CIBRS) reports, converted to the summary format, so the series is complete through the FBI's NIBRS transition.
  - FBI CDE data covers only 22–35% of CA's population in 2021, which is why it was not used.
- **Size:** 66,093,514 bytes.
- **sha256:** `ec1b521e69b522b289a4ced5ed265e6595b4f36294ce8b12ca25aa897500229c`

## ca_doj_crimes/crimes_clearances_arson_context_06222026.pdf

- **What:** the CJSC context and caveats document for the Crimes and Clearances data (revised June 2026). Original name `Crimes-Clear-Arson Context_06222026.pdf`, from https://data-openjustice.doj.ca.gov/sites/default/files/dataset/2026-07/Crimes-Clear-Arson%20Context_06222026.pdf.
- **Key caveats:**
  - homicide, rape and aggravated assault count victims; the other offenses count incidents;
  - the hierarchy rule applies;
  - the rape definition changed in 2014;
  - SRS and IBR are combined from 2021.
- **sha256:** `c08645288b92a24e5679d2cfe36fc79562e46385b7b253b63ee0e1dfb62e987d`
