# Project 4 - IFRS 9-Style ECL, Credit Stress Testing & Risk Governance

## Portfolio review path

- Start: `OPEN_THIS_FIRST.html`
- Decision summary: `EXECUTIVE_SUMMARY.md`
- Full analytical report: `main_report.md`
- Validation: `VALIDATION_SUMMARY.md`
- Limitations: `LIMITATIONS.md`
- Artifact map: `ARTIFACT_INDEX.md`

This is an IFRS 9-style educational model using transparent proxies. It is not a production provisioning engine, audited accounting model, regulatory submission or bank-approved impairment framework.

## One-Minute Summary

This project converts **186,566 positive contractual-balance proxy accounts** into two deliberately separated risk views, monthly marginal-PD cash shortfalls, macro-informed scenario and parameter stress, assumption attribution and governance evidence. Positive contractual balance does not prove that an account was actively serviced at the reporting date.

| Result | Value | Senior interpretation |
|---|---:|---|
| Current EAD proxy | $1.18B | Contractual-balance estimate at 2018-12-31 |
| View A: evidence-constrained proxy 12-month ECL | $87.5M | 7.42% of EAD; all eligible accounts retained at 12 months because SICR/Stage 3 are not assessable |
| View B: proxy-staged lifetime ECL sensitivity | $118.7M | 10.07% of EAD; management sensitivity, not an accounting allowance |
| Increment from View A to View B | $31.2M | 35.62% from applying the disclosed Stage 2 proxy and lifetime horizon |
| Stage 2 proxy share | 48.30% | Red vs illustrative appetite; driven by watchlist proxy, not observed SICR |
| Stage 2 ECL contribution | 73.17% | Main lifetime-ECL driver |
| Downside uplift vs base | 53.85% | Red scenario sensitivity |
| Severe uplift vs base | 152.34% | Tail risk reported separately |
| Top concentration | term: 60 months (65.42%) | Exposure/policy review required |

## What This Demonstrates

- 12-month versus lifetime ECL using monthly marginal PD.
- Controlled proxy staging without leaking terminal outcomes.
- LGD/EAD/EIR hierarchy and discounting to reporting date.
- Macro-informed upside/base/downside parameter stress and separate severe stress; no fitted macro satellite model is claimed.
- Sensitivity, reverse stress, concentration and risk appetite.
- Assumption-change bridge and P6-to-P4 reconciliation.
- Excel formula audit, Python automation, validation and governance.

## Run Modes

### Environment Setup

Tested with Python 3.11+ and the pinned packages in `requirements.txt`.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On macOS/Linux, use `source .venv/bin/activate` instead of the Windows activation command.

### Reviewer Quick Validation

```bash
python scripts/07_validate_final_outputs.py
```

### Core Rerun From Included Input

The package includes the full **186,566-row Project 4 analytical input**. Script 01 automatically enters reviewer mode when Project 0/6 are absent.

```bash
python scripts/01_load_validate_and_reconcile.py
python scripts/02_build_pd_and_stage.py
python scripts/03_build_lgd_ead_discount.py
python scripts/04_calculate_ecl_scenarios.py
python scripts/05_build_sensitivity_movement_and_benchmarks.py
python scripts/06_generate_excel_and_management_reports.py
python scripts/07_validate_final_outputs.py
```

### Full Author Rebuild

Requires the external Project 0 and Project 6 source folders described in `DATA_ACCESS.md`. Set `FINANCIAL_RISK_DATA_CORE` to the Project 0 data-core folder before running the full rebuild. If the environment variable or external source is absent, script 01 uses the packaged reviewer input instead. This mode recreates the Project 4 analytical input from upstream sources.

## Critical Limitation

The source has no date-aligned current PD, DPD history or valid reporting-date Stage 3 signal. Relative SICR and primary Stage 3 are therefore not assessable. View B's Stage 2 allocation is a disclosed high-risk/watchlist proxy and should not be used for accounting provision. Final checks are self-validation; independent review evidence is prepared but independent sign-off has not been performed.

## Validation

- Author self-validation checks: **PASS 156/156**.
- Phase 1 methodology gate: **PASS 11/11**.
- Excel/Python formula reconciliation: **PASS on the 5k formula sample**.
- Negative detector tests: **PASS 10/10**; these are detector-unit tests, not end-to-end corrupted-input pipeline tests.
- Portable ZIP path check: **PASS**.
- Independent review evidence is prepared; independent review/sign-off has **not** been performed.
