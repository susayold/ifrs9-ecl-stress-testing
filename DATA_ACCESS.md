# Data Access and Rebuild Modes

## Reviewer Quick Validation

Run `python scripts/07_validate_final_outputs.py`. This checks the packaged outputs without rebuilding them.

## Core Rerun From Included Project 4 Input

Run scripts 01-07 in order. The package includes `data/project4_ecl_input.csv.gz`; when external Project 0/6 inputs are absent, script 01 enters reviewer mode and validates this full analytical input before regenerating downstream artifacts. The 100k sample is retained for quick inspection.

## Full Author Rebuild

Requires local Project 0 and Project 6 folders. Set `FINANCIAL_RISK_DATA_CORE` to the Project 0 data-core folder, then run scripts 01-07 in order. If the environment variable is not set or Project 0 is absent, script 01 enters packaged reviewer mode. Full author rebuild recreates `project4_ecl_input.csv.gz` from upstream source tables.

Packaged reference snapshots under `inputs/reference_project6/` and `inputs/reference_macro/` support portable bridge/scenario context. The macro reference is an observed historical/context snapshot through the publication-safe cutoff used for this package; post-reporting-date macro values are general scenario context only and are not treated as information available at the 2018-12-31 reporting date. `source_manifest.csv` contains package hashes, row counts, FRED series IDs and snapshot notes. The full upstream public raw datasets are not duplicated inside the project package.
