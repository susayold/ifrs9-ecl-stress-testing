# IFRS 9-Style Methodology Note

This project is an IFRS 9-style educational risk model built for portfolio demonstration. It uses transparent proxy assumptions and public or derived data. It is not a production provisioning engine, audited accounting model, regulatory submission or bank-approved impairment framework.

## Measurement

- Stage 1: monthly marginal defaults over the shorter of 12 months or remaining life.
- Stage 2: monthly marginal defaults over remaining contractual life.
- Stage 3: EAD less discounted recoveries; fallback `EAD x LGD` only in synthetic controls because no valid primary Stage 3 indicator exists.
- Expected losses are discounted to the reporting date using contractual rate as an EIR proxy.
- Upside, base and downside ECL are probability-weighted; severe stress is separate.

## SICR

IFRS 9 SICR concerns deterioration since initial recognition. The source lacks a defensible current PD, so relative SICR is disabled. D/E risk grades are used as a transparent high-risk/watchlist staging proxy, not as bank-approved SICR evidence.
