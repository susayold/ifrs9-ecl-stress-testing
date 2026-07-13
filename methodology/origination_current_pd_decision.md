# Origination vs Current PD Decision

The frozen Project 3/P6 account PD is based on origination-time information and is retained as `pd_origination_proxy`. The available enriched `loan_status` is a terminal binary outcome, not a dated current-state signal. Using it to construct current PD would leak the target.

For computation, `pd_current_proxy` is held equal to origination PD, but `relative_sicr_eligible_flag` is zero and the relative trigger is Not Applicable. This equality is a fallback, not evidence that risk remained unchanged.
