# Project 4 Data Availability Assessment

## Decision

The primary build uses **186,566 positive contractual-balance proxy accounts** from a documented P6/enriched accepted-loan common population of **325,255** records.

These records are not described as confirmed active serviced accounts. Positive reconstructed contractual balance is a measurement eligibility proxy, not evidence of live servicing status at the reporting date.

## Run Mode

`Packaged reviewer/core rerun from included input`

## Available / Derived

- Observed: loan ID, issue date, term, contractual rate, installment, original amount and segmentation fields.
- Derived: fixed reporting date, months on book, remaining term, maturity date and contractual-balance EAD proxy.
- Proxy: origination PD, LGD, EIR and reporting-date EAD.

## Unavailable for Primary Staging

- Date-aligned current PD.
- Monthly DPD or arrears history.
- Reporting-date loan status followed by a forward outcome window.
- Workout recovery cash flows and true EIR schedule.

The available binary `loan_status` is a terminal target. It is excluded from current PD, SICR and Stage 3 allocation to prevent leakage.
