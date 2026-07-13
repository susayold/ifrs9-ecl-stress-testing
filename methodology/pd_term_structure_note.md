# PD Term Structure

Annual PD is converted to monthly hazard as `1 - (1-PD_12m)^(1/12)`. Marginal PD in month m equals survival through month m-1 multiplied by monthly hazard. Stage 1 is capped at 12 months; Stage 2 uses remaining life. The sum of marginal PD is reconciled to cumulative lifetime PD.
