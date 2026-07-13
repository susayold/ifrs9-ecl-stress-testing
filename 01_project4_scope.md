# Project 4 Scope Lock

This project is an IFRS 9-style educational risk model built for portfolio demonstration. It uses transparent proxy assumptions and public or derived data. It is not a production provisioning engine, audited accounting model, regulatory submission or bank-approved impairment framework.

## Locked Population

- Common P6/enriched accepted population: **325,255** accounts before reporting-date eligibility filters.
- Fixed reporting date: **2018-12-31**.
- Eligible positive contractual-balance proxy population: **186,566** accounts.
- The binary enriched `loan_status` is a terminal good/bad outcome and is excluded from staging.

## Locked Methodology

- P3/P6 formula-first PD is `pd_origination_proxy`.
- No observed reporting-date PD exists; relative SICR is not applicable in the primary layer.
- Stage 2 primary proxy uses the frozen D/E watchlist threshold (`PD >= 20%`).
- Stage 3 is not assessable in the primary layer because no date-aligned credit-impaired indicator exists.
- Current EAD is a contractual balance proxy; future EAD is constant in the base case.
- Movement reporting is an assumption-change bridge on the same population.
- P6 reconciliation is performed on the common population and is not forced to equal the full P6 baseline.
