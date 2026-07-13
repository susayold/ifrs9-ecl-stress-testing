# SICR and Stage Logic

1. Missing critical data: Exception.
2. Date-aligned credit-impaired/90+ DPD evidence: Stage 3. No such evidence exists in the primary source.
3. Reliable 30+ DPD or relative deterioration: Stage 2. Not available in the primary source.
4. Frozen D/E watchlist proxy or origination PD >= 20%: Stage 2 proxy.
5. Otherwise: Stage 1.

`bad_flag` and terminal binary `loan_status` are prohibited from reporting-date staging.
