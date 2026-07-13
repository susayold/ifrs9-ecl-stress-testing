# PROJECT 4 MASTER PLAN
# IFRS 9-Style ECL, Credit Stress Testing & Risk Governance

> **Project type:** Senior Credit Risk / Financial Risk / IFRS 9-style modeling  
> **Portfolio role:** Convert Project 3 PD outputs into forward-looking expected credit loss, staging, scenario analysis, stress testing and risk committee reporting.  
> **Positioning:** Educational and portfolio-grade IFRS 9-style framework using transparent proxy assumptions.  
> **Version:** 1.2 — final methodology and quantitative gates locked for build  
> **Non-claim:** This is not a production provisioning engine, audited IFRS 9 model, regulatory submission or bank-approved impairment system.

---


# 0. Build-Lock Decisions — Version 1.2 Final

The following decisions are mandatory and must be fixed before the first modeling script is written.

## 0.1 Origination PD and current PD decision

The Project 3 score is based mainly on origination-time application characteristics. Therefore:

```text
Project 3 account-level PD = pd_origination_proxy
```

It must not automatically be relabeled as a genuine reporting-date current PD.

Project 4 will use two clearly separated layers:

### Layer A — Primary data-backed ECL layer

- `pd_origination_proxy` comes from the frozen Project 3 account-level PD input.
- `pd_current_proxy` is created only when a reliable reporting-date deterioration signal is available, such as a status that is valid at the chosen reporting date.
- Status-based multipliers may be used as transparent proxies:

| Reporting-date state | Illustrative multiplier |
|---|---:|
| Current / no observed deterioration | 1.00x |
| In Grace Period | 1.50x |
| Late 16–30 days | 2.00x |
| Late 31–120 days | 3.00x |
| Default / Charged Off | Stage 3 backstop |

### Multiplier justification and calibration decision

The status-deterioration multipliers must not be used merely because they are directionally reasonable. Before locking them, Project 4 must determine whether the available LendingClub status field is:

1. a date-aligned reporting-date status with a subsequent forward outcome window; or
2. a terminal/final status that overlaps with the target outcome.

If a valid reporting-date status and forward outcome window are available, the preferred calibration is:

```text
status_multiplier_s
= forward_bad_rate_for_status_s
  / forward_bad_rate_for_current_status
```

The resulting ratios must be capped where necessary, smoothed for small samples, checked for monotonic deterioration and sensitivity tested.

If the status field is terminal, final or otherwise overlaps with the default target, it must not be used to calibrate current PD because that would introduce target leakage. In that case:

- the multipliers remain illustrative expert proxies;
- they are used only in the synthetic SICR controls-testing layer;
- the primary data-backed layer disables relative SICR for affected records;
- the source is labelled `illustrative portfolio proxy`, not `observed calibration`.

Required decision file:

```text
methodology/status_multiplier_calibration_decision.md
```

Required calibration output where defensible:

```text
outputs/status_multiplier_calibration.csv
```

```text
pd_current_proxy
= min(pd_origination_proxy × status_deterioration_multiplier, 0.9999)
```

- A relative SICR trigger is applied only when the reporting-date deterioration signal is reliable.
- If no reliable current-state signal exists, the relative SICR trigger is disabled for that record.
- `bad_flag` is used for validation or historical outcome analysis. It must not be used as a staging input if it represents information occurring after the reporting date.

### Layer B — Synthetic SICR control-testing layer

A separate synthetic layer may apply controlled PD multipliers to demonstrate that relative SICR rules fire correctly.

This layer is used for:

- UAT of 2x/3x/4x deterioration thresholds.
- Sensitivity analysis.
- Control testing.
- Explaining how the methodology would operate with true longitudinal PD data.

It must not be presented as observed portfolio deterioration.

### Consequence

If the available LendingClub snapshot does not contain a defensible current-state PD signal, Stage 2 in the primary layer will be driven by documented absolute-risk, arrears/status and watchlist proxies. The report must disclose that a true “increase since initial recognition” cannot be measured from a single origination snapshot alone.

## 0.2 EAD projection decision

`Current EAD` is the outstanding balance at the reporting date and is the opening exposure for future ECL projection.

Project 4 will use:

```text
MVP base case: constant EAD over the remaining horizon
Sensitivity 1: linear run-off from current EAD
Sensitivity 2: contractual amortisation, only if reliable payment schedule fields exist
```

Constant EAD is intentionally conservative and avoids false precision. Linear run-off is not described as observed cash-flow behaviour.

## 0.3 ECL movement decision

Because a genuine prior-period portfolio snapshot is not currently available, Project 4 will not claim a true IFRS 7 period-to-period roll-forward.

The required MVP output is an:

```text
Assumption-Change ECL Bridge on the same frozen population
```

- Opening ECL: ECL under a documented prior assumption set.
- Closing ECL: ECL under the current approved assumption set.
- Sequential attribution: staging, PD, LGD, EAD, discounting and scenario weights.

A true opening-to-closing movement bridge will be added only if a reliable `t-1` snapshot becomes available.

## 0.4 Scope-control decision

- Excel workbook: 13 tabs maximum for MVP/Gold build.
- Python pipeline: 7 main scripts.
- Logging: Python built-in `logging` with one rotating text log plus validation outputs.
- No separate production-style run-log, error-log and DQ-log databases unless a later extension justifies them.

## 0.5 Cross-project reconciliation decision

Project 4 must reconcile against the frozen Project 6 expected-loss results on a common population.

The bridge must explain differences caused by:

- Population scope.
- Stage 1 versus lifetime Stage 2 treatment.
- Stage 3 treatment.
- Scenario weighting.
- Discounting.
- LGD methodology.
- EAD projection.

This cross-project bridge is a mandatory deliverable, not an optional appendix.

---

# 1. Executive Objective

Project 4 must demonstrate that the analyst can move beyond model development and answer the questions a senior Risk function actually cares about:

1. How much expected credit loss exists today?
2. Which accounts are Stage 1, Stage 2 and Stage 3?
3. Why did ECL increase or decrease?
4. What assumptions drive the result?
5. How sensitive is ECL to PD, LGD, EAD, SICR and macroeconomic conditions?
6. Which portfolios or segments contribute most to risk?
7. Are scenarios consistent with risk appetite?
8. What controls, validation and governance are required before management relies on the numbers?
9. What should the Risk Committee do next?

The final project must therefore include five connected layers:

```text
Data readiness
→ IFRS 9-style methodology
→ Account-level ECL engine
→ Scenario and stress analysis
→ Governance, monitoring and management action
```

---

# 2. Senior Risk Capability Coverage

Project 4 must evidence the following senior-level capabilities.

## 2.1 Credit risk methodology

- 12-month vs lifetime ECL distinction.
- Stage 1, Stage 2 and Stage 3 logic.
- Significant Increase in Credit Risk, or SICR.
- PD, LGD and EAD assumptions.
- Marginal PD term structure.
- Discounting using EIR or documented proxy.
- Default definition and credit-impaired treatment.
- Recovery and write-off assumptions.

## 2.2 Portfolio risk management

- ECL by segment, grade, vintage and product.
- Stage migration and concentration analysis.
- High-risk segment identification.
- Risk appetite comparison.
- Early warning indicators.
- Scenario sensitivity.
- Management actions and escalation.

## 2.3 Stress testing

- Base, upside, downside and severe stress scenarios.
- Macro-conditioned PD and LGD adjustments.
- Probability-weighted ECL.
- Reverse stress logic.
- Capital/provision buffer interpretation.
- Scenario concentration and tail-risk analysis.

## 2.4 Model risk and validation

- Input contract.
- Assumption register.
- Methodology note.
- Reconciliation.
- Data quality checks.
- Backtesting or proxy validation.
- Sensitivity testing.
- Benchmark comparison.
- Limitation disclosure.
- Independent-review checklist.

## 2.5 Governance and controls

- Version control.
- Change log.
- Owner and approver matrix.
- Risk Committee memo.
- Monitoring cadence.
- Escalation triggers.
- Exception management.
- Audit evidence.
- Model-use boundaries.
- Sign-off requirements.

## 2.6 Business communication

- Executive summary.
- Non-technical risk committee memo.
- Technical methodology note.
- Scenario recommendation.
- Clear explanation of uncertainty.
- Practical management actions.

---

# 3. Project Scope

## 3.1 In scope

- Consumer credit portfolio.
- Account-level Stage 1/2/3 proxy allocation.
- 12-month ECL.
- Lifetime ECL approximation.
- PD term structure approximation.
- LGD assumptions or loan-level proxy.
- EAD proxy.
- Forward-looking macro scenarios.
- Probability-weighted ECL.
- Severe stress testing.
- Sensitivity analysis.
- ECL movement bridge.
- Segment concentration.
- Excel model.
- Python automation.
- Validation and governance pack.
- Risk Committee reporting.

## 3.2 Out of scope

- Production IFRS 9 provisioning.
- Audited accounting treatment.
- Regulatory reporting submission.
- Bank-approved SICR methodology.
- Basel IRB capital calculation.
- Real recovery cash-flow model.
- Real prepayment model.
- Real cure model.
- Real EIR amortisation engine.
- Real collateral valuation model.
- Real macroeconomic satellite model.
- Real general ledger integration.

## 3.3 Required disclaimer

Every public-facing file must include:

```text
This project is an IFRS 9-style educational risk model built for portfolio demonstration.
It uses transparent proxy assumptions and public or derived data.
It is not a production provisioning engine, audited accounting model,
regulatory submission or bank-approved impairment framework.
```

---

# 4. Official Business Questions

## Primary question

```text
How can the current credit portfolio be translated into a transparent,
forward-looking expected-credit-loss view that supports staging,
scenario analysis, stress testing and management action?
```

## Supporting questions

1. What is total 12-month and lifetime ECL?
2. How is ECL distributed across Stage 1, Stage 2 and Stage 3?
3. Which segments drive the largest ECL contribution?
4. Which accounts trigger SICR and why?
5. How much does ECL change under downside and severe scenarios?
6. How sensitive is ECL to PD, LGD, EAD and scenario weights?
7. What movements explain opening-to-closing ECL?
8. Which assumptions are most material?
9. Which limitations prevent production use?
10. What action should Risk Committee take?

---

# 5. Population and Measurement Design

## 5.1 Population

The primary population should be:

```text
Historical accepted/booked consumer-loan accounts with available
Project 3-derived PD or risk proxy, exposure information,
loan status and segment attributes.
```

## 5.2 Population restrictions

- Exclude invalid IDs.
- Exclude duplicate accounts.
- Exclude accounts with impossible exposure values.
- Separate defaulted/charged-off accounts.
- Flag missing PD.
- Flag missing maturity.
- Flag accounts without usable EAD.
- Retain excluded counts in reconciliation.

## 5.3 Required reconciliation

```text
Raw account count
- duplicate accounts
- invalid PD
- invalid EAD
- missing essential fields
= eligible ECL population
```

Create:

```text
reports/population_reconciliation.csv
```

## 5.4 Measurement date

Choose one fixed portfolio reporting date:

```text
reporting_date = latest reliable observation date in available data
```

Every time-dependent calculation must reference the same reporting date.

---

# 6. Project 4 Input Contract

Create:

```text
data_contract/p4_input_contract.csv
```

Required columns:

| Field | Requirement | Use | Source | Proxy status |
|---|---|---|---|---|
| `loan_id` | Required | Primary key | P0/P3 | Observed |
| `reporting_date` | Required | Snapshot date | Derived | Derived |
| `issue_date` | Required | Origination timing | P0 | Observed |
| `maturity_date` | Preferred | Remaining maturity | Derived from term | Derived |
| `remaining_term_months` | Required | Lifetime horizon | Derived | Derived |
| `pd_origination_proxy` | Required | Origination credit-risk baseline | Frozen P3 account-level PD | Proxy |
| `pd_current_proxy` | Conditional | Reporting-date risk after observed/proxy deterioration | Derived only when a defensible current-state signal exists | Proxy |
| `current_state_signal` | Conditional | Supports reporting-date deterioration assessment | Loan status/arrears snapshot | Observed or proxy |
| `status_deterioration_multiplier` | Conditional | Converts origination PD to current PD proxy | Assumption register | Proxy |
| `bad_flag` | Required for validation | Historical outcome/backtesting; not automatically a staging input | P3 | Observed/derived |
| `loan_status` | Required | Reporting-date Stage 3/arrears backstop only if date-aligned | P0 | Observed |
| `dpd_proxy` | Optional | 30/90 DPD backstop | P2/synthetic | Proxy |
| `ead` | Required | Exposure | P0-derived | Proxy |
| `lgd` | Required | Loss severity | P3/P0/assumption | Proxy |
| `recovery_rate` | Optional | LGD support | P0/P3 | Proxy |
| `effective_interest_rate` | Preferred | Discounting | int_rate proxy | Proxy |
| `risk_grade` | Required | Segmentation | P3 | Derived |
| `fico_band` | Optional | Segment analysis | P0 | Observed/derived |
| `dti_band` | Optional | Segment analysis | P0 | Observed/derived |
| `term` | Preferred | Maturity | P0 | Observed |
| `purpose` | Optional | Segment analysis | P0 | Observed |
| `home_ownership` | Optional | Segment analysis | P0 | Observed |
| `macro_period` | Required | Scenario link | Derived | Derived |

## 6.1 Input classification

Every input must be marked:

```text
Observed
Derived
Proxy
Synthetic
Unavailable
```

## 6.2 Input validation

Checks:

- `loan_id` unique.
- `pd_current_proxy` between 0 and 1.
- `pd_origination_proxy` between 0 and 1.
- `ead >= 0`.
- `0 <= lgd <= 1`.
- `remaining_term_months >= 0`.
- `effective_interest_rate >= 0`.
- `bad_flag in {0,1}`.
- Stage 3 status consistency.
- No impossible date order.

---

# 7. Data Availability Assessment

Create:

```text
data_contract/p4_data_availability_check.md
```

The file must classify every field:

## 7.1 Available directly

Examples:

- Loan ID.
- Loan status.
- Issue date.
- Funded amount.
- Total payment.
- Risk grade.
- Project 3-derived score or PD proxy.
- Bad flag.

## 7.2 Derived

Examples:

- Remaining maturity.
- Reporting date.
- EAD.
- Stage.
- Scenario-adjusted PD.
- Lifetime PD.
- Discount factor.

## 7.3 Proxy

Examples:

- Origination PD.
- Current PD.
- LGD.
- EIR.
- DPD.
- Recovery rate.
- Prepayment.

## 7.4 Unavailable

Examples:

- True monthly arrears history.
- True contractual cash flows.
- Bank recovery schedules.
- True model-approved lifetime PD curves.
- True cure rate.
- True write-off timing.
- True collateral recovery.
- Audited SICR evidence.

## 7.5 Decision rule

```text
If a required field is unavailable:
1. define a transparent proxy;
2. justify it;
3. sensitivity test it;
4. disclose it;
5. never present it as observed data.
```

---

# 8. IFRS 9-Style Methodology

Create:

```text
methodology/methodology_note_ifrs9_style.md
```

## 8.1 Stage 1

Accounts without significant increase in credit risk.

```text
12-month ECL = PD_12m × LGD × EAD × Discount Factor
```

## 8.2 Stage 2

Accounts with significant increase in credit risk.

```text
Lifetime ECL
= Σ from t=1 to T
  Marginal_PD_t × LGD_t × EAD_t × Discount_Factor_t
```

## 8.3 Stage 3

Credit-impaired or defaulted accounts.

Simplified portfolio treatment:

```text
Stage 3 ECL
= EAD - Present Value of Expected Recoveries
```

If recovery schedule is unavailable:

```text
Stage 3 ECL proxy = EAD × LGD_defaulted
```

The proxy must be separately disclosed.

---

# 9. Marginal PD Term Structure

## 9.1 Cumulative lifetime PD approximation

```text
Cumulative_PD_t = 1 - (1 - PD_12m)^t
```

where `t` is measured in years.

## 9.2 Marginal PD

```text
Marginal_PD_t = Cumulative_PD_t - Cumulative_PD_(t-1)
```

## 9.3 Monthly approximation

```text
Monthly hazard = 1 - (1 - PD_12m)^(1/12)
```

```text
Marginal_PD_month_m
= Survival_(m-1) × Monthly_hazard
```

## 9.4 Required controls

- Sum of marginal PD must equal cumulative lifetime PD.
- Marginal PD must be non-negative.
- Lifetime PD must be between current 12M PD and 100%.
- Remaining horizon must not exceed contractual maturity.
- Stage 1 uses only 12-month horizon, capped by remaining maturity.

---

# 10. SICR and Stage Allocation

## 10.1 Stage allocation hierarchy

Priority:

```text
Priority 0: Invalid or missing critical data → Exception
Priority 1: Reporting-date default/credit-impaired backstop → Stage 3
Priority 2: Reliable 90+ DPD backstop → Stage 3
Priority 3: Reliable 30+ DPD backstop → Stage 2
Priority 4: Relative PD deterioration → Stage 2, only where a defensible current PD proxy exists
Priority 5: Absolute current-risk threshold → Stage 2
Priority 6: Watchlist/high-risk qualitative proxy → Stage 2
Priority 7: Otherwise → Stage 1
```

## 10.2 Primary observed/proxy staging logic

Stage 3 if reporting-date evidence shows:

```text
loan_status in {Default, Charged Off}
OR reliable dpd_proxy > 90
OR another documented credit-impaired indicator is present
```

Important:

```text
bad_flag must not be used as a reporting-date Stage 3 trigger
if it contains future outcome information relative to the reporting date.
```

Stage 2 if not Stage 3 and any reliable condition is true:

```text
pd_current_proxy / pd_origination_proxy >= 3
OR pd_current_proxy - pd_origination_proxy >= 5 percentage points
OR pd_current_proxy >= 15%
OR reliable dpd_proxy > 30
OR risk_grade/watchlist proxy meets the documented threshold
```

Stage 1 otherwise.

## 10.3 Relative SICR availability rule

For every account create:

```text
relative_sicr_eligible_flag
```

Set it to `1` only if both origination and reporting-date PD proxies are defensible and refer to different points in time.

If:

```text
pd_current_proxy = pd_origination_proxy
```

because no current-state information exists, then:

```text
relative_sicr_eligible_flag = 0
relative SICR trigger = Not Applicable
```

The project must report the percentage of accounts for which relative SICR is available.

## 10.4 Synthetic SICR control test

A separate synthetic control-testing dataset may create 2x, 3x and 4x deterioration cases. These cases validate rule execution but are excluded from observed portfolio conclusions.

## 10.5 Important control

SICR criteria are project assumptions, not universal IFRS 9 rules.

All thresholds, multipliers and eligibility rules must exist in:

```text
assumption_register.csv
```

## 10.6 SICR sensitivity

Test:

- Relative PD multiplier: 2x, 3x, 4x, only for eligible/proxy-test records.
- Absolute current-PD threshold: 10%, 15%, 20%.
- Absolute PD increase: 3pp, 5pp, 8pp.
- DPD backstop on/off where only proxy data exists.
- Status multiplier alternatives.
- Primary layer versus synthetic SICR layer.

---

# 11. PD Framework

## 11.1 Locked PD interpretation

The Project 3 model uses origination-time application characteristics. Therefore its frozen account-level PD is used as:

```text
pd_origination_proxy
```

It is not automatically treated as a genuine reporting-date current PD.

Required wording:

```text
The PD input is a frozen Project 3-derived origination-risk estimate used
for portfolio scenario analysis. It is not an audited, production-calibrated
IFRS 9 PD model and does not by itself provide longitudinal SICR evidence.
```

## 11.2 Current PD proxy construction and multiplier governance

Where a reporting-date state is defensible:

```text
pd_current_proxy
= min(pd_origination_proxy × status_deterioration_multiplier, 0.9999)
```

Illustrative starting multipliers:

| Current-state signal | Starting multiplier |
|---|---:|
| Current / no observed deterioration | 1.00x |
| In Grace Period | 1.50x |
| Late 16–30 days | 2.00x |
| Late 31–120 days | 3.00x |
| Default / Charged Off | Stage 3 treatment |

These values are not automatically treated as calibrated parameters.

### Preferred evidence hierarchy

1. **Observed calibration:** derive forward bad-rate ratios by reporting-date status, using only a date-aligned status snapshot and a later performance window.
2. **Segment-supported proxy:** derive ratios using a comparable delinquency/status grouping with sufficient observations.
3. **Illustrative expert proxy:** use the starting multipliers only for controls testing and sensitivity analysis.

Observed calibration formula:

```text
Observed multiplier for status s
= Forward bad rate of status s
  / Forward bad rate of Current status
```

### Leakage control

If `loan_status` is a terminal or final outcome field, or if it overlaps with the target definition, it must not be used to construct `pd_current_proxy` in the primary layer.

In that case:

```text
relative_sicr_eligible_flag = 0
relative_sicr_result = Not Applicable
```

The multiplier table may still be used in a clearly separated synthetic controls-testing layer.

### Required documentation

Create:

```text
methodology/status_multiplier_calibration_decision.md
outputs/status_multiplier_calibration.csv
```

The decision file must record:

- exact status field used;
- status observation date;
- forward performance window;
- sample counts by status;
- observed bad rate by status;
- ratio versus Current;
- whether the ratio is used, capped, smoothed or rejected;
- leakage assessment;
- final source classification: Observed / Derived / Illustrative.

All final multipliers must be sensitivity tested.

## 11.3 No-current-PD fallback

If the data cannot support a date-aligned current-state signal:

- Do not manufacture an observed current PD.
- Set relative SICR to Not Applicable.
- Use absolute-risk/watchlist staging only as a disclosed educational proxy.
- Run relative SICR only in the synthetic controls-testing layer.
- Quantify how much Stage 2 allocation depends on absolute rather than relative triggers.

## 11.4 PD monitoring

- Average origination PD by stage.
- Average current PD proxy by stage where available.
- Relative-SICR eligibility rate.
- Stage 2 accounts by trigger type.
- PD by grade.
- PD distribution shift.
- Calibration gap where historical outcomes are valid.
- Scenario uplift.
- Tail concentration.

## 11.5 Required SICR trigger attribution output

Create:

```text
outputs/sicr_trigger_attribution.csv
outputs/sicr_trigger_overlap_matrix.csv
```

Each account may fire multiple SICR indicators. Therefore, Project 4 must report both:

### A. Primary trigger attribution

Assign one `primary_stage_trigger` using the fixed hierarchy:

```text
Stage 3 default/credit-impaired
→ 90+ DPD
→ 30+ DPD/status deterioration
→ Relative PD trigger
→ Absolute PD increase
→ Absolute PD level
→ Watchlist/high-risk proxy
→ No SICR
```

Primary-trigger counts must be mutually exclusive and reconcile exactly to Stage 2 and Stage 3 account populations.

### B. All-trigger flags

Retain separate Boolean flags for every trigger fired:

- `relative_pd_trigger_flag`
- `absolute_pd_increase_trigger_flag`
- `absolute_pd_level_trigger_flag`
- `dpd_status_trigger_flag`
- `watchlist_trigger_flag`
- `stage3_backstop_flag`

All-trigger counts are non-additive because one account may fire several indicators.

### C. Overlap reporting

The overlap output must show:

- accounts firing exactly one trigger;
- accounts firing two or more triggers;
- most common trigger combinations;
- overlap rate within Stage 2;
- relative-SICR not-applicable count.

Required controls:

```text
Sum(primary Stage 2 trigger counts) = Total Stage 2 accounts
Sum(primary Stage 3 trigger counts) = Total Stage 3 accounts
All-trigger counts may exceed total staged accounts and must be labelled non-additive
```

This approach keeps reconciliation simple while preserving evidence that multiple warning signals may coexist.


---

# 12. LGD Framework

## 12.1 LGD definition

```text
LGD = 1 - Recovery Rate
```

## 12.2 LGD hierarchy

1. Loan-level recovery-derived LGD.
2. Segment-level observed proxy.
3. Project 3 loan-level LGD proxy.
4. Portfolio assumption.
5. Stress-adjusted LGD.

## 12.3 Recommended segmentation

- Stage.
- Risk grade.
- Product/term.
- Secured vs unsecured if available.
- Defaulted vs non-defaulted.
- Recovery band.

## 12.4 LGD scenario adjustment

Example:

```text
Upside: LGD × 0.90
Base: LGD × 1.00
Downside: LGD × 1.15
Severe: LGD × 1.30
```

Cap at 100%.

## 12.5 Stage 3 LGD calibration and fallback

Preferred approach:

```text
Observed default LGD
= 1 - Recoveries / Exposure at Default
```

Calculate this at loan level where possible, then aggregate by relevant segment with outlier controls.

If recovery/EAD fields are insufficient, use the following transparent fallback:

```text
Stage 1/2 fallback LGD = 70%
Stage 3 fallback LGD = 80%
```

Alternative implementation when an account-level Stage 1/2 LGD proxy exists:

```text
Stage 3 LGD = min(Stage 1/2 LGD + 10 percentage points, 100%)
```

Required sensitivity:

```text
Stage 3 LGD = 70%, 80%, 90%
```

The 80% fallback is an educational assumption, not a calibrated production parameter.

## 12.6 LGD sensitivity

Test:

- +5 percentage points.
- +10 percentage points.
- -5 percentage points.
- Segment-specific stress.
- Stage 3 recovery haircut.

## 12.7 Required disclosure

LGD must be described as:

```text
Portfolio proxy, not a validated downturn LGD or regulatory LGD.
```

---

# 13. EAD Framework

## 13.1 EAD hierarchy

1. Current outstanding principal at the reporting date.
2. Funded amount minus principal paid.
3. Funded amount minus documented repayment proxy.
4. Funded amount as conservative fallback.

## 13.2 EAD formula

Preferred:

```text
EAD_0 = Current Outstanding Principal Balance at reporting date
```

Proxy:

```text
EAD_0 = max(Funded Amount - Estimated Principal Paid, 0)
```

## 13.3 Locked Stage 2 future-EAD approach

The starting balance is the current reporting-date EAD. Future EAD projection is measured from that point forward.

### MVP base case — constant EAD

```text
EAD_t = EAD_0
```

This is conservative and avoids pretending that an unavailable contractual cash-flow schedule is observed.

### Sensitivity — linear run-off from current EAD

```text
EAD_t = EAD_0 × max(1 - t / remaining_term, 0)
```

This is a future run-off from current outstanding, not a second deduction from original balance. However, it remains a simplified assumption and is not the default production claim.

### Preferred upgrade — contractual amortisation

Use installment, rate and remaining term only if a reliable schedule can be reconstructed and reconciled.

## 13.4 Controls

- `EAD_0` must reconcile to the reporting-date exposure source.
- Future EAD must never exceed a documented scenario cap.
- EAD cannot be negative.
- The sum of projected principal reductions cannot exceed current EAD.
- Closed/fully paid accounts with zero exposure must not create future ECL.
- Constant and amortising assumptions must be separately identified.

## 13.5 EAD sensitivity

- Constant EAD — MVP base.
- Linear amortisation.
- Contractual amortisation if available.
- Faster repayment.
- Slower repayment.
- Prepayment assumption.
- No-prepayment conservative case.

## 13.6 Limitation

```text
EAD is a reporting-date exposure proxy. It does not include undrawn commitments,
credit conversion factors, behavioural drawdowns or a validated prepayment model.
```

---

# 14. Discounting

## 14.1 Why discounting is required

Expected credit loss reflects the timing of expected cash shortfalls. A loss expected farther in the future does not have the same present value as an immediate loss.

Project 4 discounts expected shortfalls back to:

```text
the portfolio reporting date
```

It does not discount them back to the original loan-origination date.

## 14.2 Discount-rate principle

The conceptual rate is the original effective interest rate, or an appropriate approximation where the actual EIR is unavailable.

A risk-free rate is not used as the base discount rate because this model is measuring the present value of contractual cash shortfalls under the instrument's effective-interest-rate framework, not pricing a standalone market-risk exposure.

## 14.3 Discount factor

Annual form:

```text
Discount Factor_t = 1 / (1 + EIR)^t
```

Monthly form:

```text
Discount Factor_m = 1 / (1 + EIR)^(m/12)
```

## 14.4 EIR proxy hierarchy

1. Original effective interest rate if available.
2. Contractual interest rate at origination.
3. Segment-average origination rate.
4. Portfolio-average rate as last-resort proxy.

The project must never use a later repricing rate without explaining the reason.

## 14.5 Timing convention

- Each marginal loss is discounted from its expected loss month to the reporting date.
- Stage 1 is capped at the shorter of 12 months or remaining contractual life.
- Stage 2 is discounted across remaining contractual life.
- Stage 3 expected recoveries are discounted according to their assumed recovery timing.

## 14.6 Controls

- EIR non-negative unless an exceptional instrument is documented.
- Discount factor between 0 and 1.
- Discount factor equals 1 at the reporting date.
- Longer horizons produce lower present values for positive EIR.
- Weighted ECL with discounting should normally not exceed the equivalent undiscounted result on the same assumptions.
- Reporting-date alignment must be consistent across accounts.

## 14.7 Sensitivity

- Contractual/EIR proxy.
- EIR proxy ±2pp.
- Portfolio-average EIR.
- No discounting as an explanatory sensitivity only.
- Recovery timing shifted later for Stage 3.

## 14.8 Required disclosure

```text
Discounting uses an EIR proxy because a true effective-interest-rate schedule
is not available. Results are therefore IFRS 9-style estimates rather than
audited impairment measurements.
```

---

# 15. Macro Scenario Framework

Create:

```text
scenarios/macro_scenario_register.csv
```

## 15.1 Required scenarios

| Scenario | Description | Weight |
|---|---|---:|
| Upside | Stronger growth and lower unemployment | 15% |
| Base | Central expectation | 60% |
| Downside | Slower growth and higher unemployment | 25% |
| Severe | Tail event, not probability-weighted | 0% |

Weights must sum to 100% for weighted scenarios.

## 15.2 Scenario variables

- GDP growth.
- Unemployment.
- Interest rate.
- Inflation.
- House price or consumer stress proxy.
- Credit growth if available.

## 15.3 Scenario adjustments

Simplified approach:

```text
PD_scenario = min(PD_base × PD_multiplier, 99.99%)
LGD_scenario = min(LGD_base × LGD_multiplier, 100%)
EAD_scenario = EAD_base × EAD_multiplier
```

Example:

| Scenario | PD multiplier | LGD multiplier | EAD multiplier |
|---|---:|---:|---:|
| Upside | 0.80 | 0.90 | 0.98 |
| Base | 1.00 | 1.00 | 1.00 |
| Downside | 1.35 | 1.15 | 1.03 |
| Severe | 2.00 | 1.30 | 1.08 |

## 15.4 Probability-weighted ECL

```text
Weighted ECL
= 15% × Upside ECL
+ 60% × Base ECL
+ 25% × Downside ECL
```

## 15.5 Severe stress

Severe scenario must be reported separately, not included in weighted ECL unless explicitly approved.

---

# 16. Scenario Governance

Each scenario requires:

- Owner.
- Source.
- Date.
- Rationale.
- Probability.
- Approval status.
- Change trigger.
- Limitation.
- Sensitivity range.

Create:

```text
scenarios/scenario_governance_register.csv
```

---

# 17. Risk Appetite Framework

Create:

```text
governance/p4_risk_appetite_register.csv
```

Suggested metrics:

| Metric | Green | Yellow | Red | Owner |
|---|---:|---:|---:|---|
| Weighted ECL rate | ≤ Base budget | 0–10% above | >10% above | Credit Risk |
| Stage 2 share | ≤15% | 15–25% | >25% | Portfolio Risk |
| Stage 3 share | ≤5% | 5–8% | >8% | Credit Risk |
| Downside uplift | ≤25% | 25–50% | >50% | Risk Committee |
| Severe uplift | ≤75% | 75–125% | >125% | CRO |
| Top segment ECL concentration | ≤25% | 25–40% | >40% | Portfolio Risk |
| Missing critical input | <1% | 1–5% | >5% | Data Owner |
| Stage override rate | <2% | 2–5% | >5% | Model Governance |

Important:

```text
These thresholds are educational governance assumptions,
not bank-approved risk appetite limits.
```

---

# 18. Core Model Outputs

## 18.1 Account-level output

Create:

```text
outputs/ecl_account_level.csv.gz
```

Columns:

- `loan_id`
- `stage`
- `stage_reason`
- `pd_origination_proxy`
- `pd_current_proxy`
- `pd_12m`
- `pd_lifetime`
- `lgd_base`
- `ead_current`
- `eir_proxy`
- `ecl_upside`
- `ecl_base`
- `ecl_downside`
- `ecl_weighted`
- `ecl_severe`
- `risk_grade`
- `segment`
- `exception_flag`

## 18.2 Aggregated outputs

- `ecl_by_stage.csv`
- `ecl_by_grade.csv`
- `ecl_by_segment.csv`
- `scenario_ecl_summary.csv`
- `stage_allocation_summary.csv`
- `sicr_trigger_summary.csv`
- `top_ecl_contributors.csv`
- `risk_appetite_status.csv`
- `exception_summary.csv`

---

# 19. ECL Movement and Attribution Analysis

Create:

```text
reports/assumption_change_ecl_bridge.csv
reports/ecl_movement_methodology_note.md
```

## 19.1 Locked MVP approach — same-population assumption bridge

Because a reliable prior-period account snapshot is unavailable, the MVP must not claim a true period-to-period IFRS 7 roll-forward.

Use the same frozen population for opening and closing calculations.

```text
Opening ECL
= ECL under the documented prior assumption set
```

```text
Closing ECL
= ECL under the current approved assumption set
```

Sequential bridge:

```text
Opening ECL
+ Stage-allocation methodology change
+ PD parameter change
+ LGD parameter change
+ EAD projection change
+ Discounting change
+ Macro scenario-weight change
= Closing ECL
```

Every step changes one driver while holding all other drivers constant.

## 19.2 Required attribution method and order convention

Use a fixed sequential order and disclose it because sequential attribution is order-dependent.

Locked order:

1. Population/scope adjustment.
2. Staging change.
3. PD parameter change.
4. LGD parameter change.
5. EAD projection change.
6. Discounting change.
7. Scenario-weight change.

Staging is placed before PD because stage assignment changes the applicable PD horizon. Applying PD changes first could allocate part of the lifetime-PD uplift to the wrong movement bucket.

Required wording:

```text
The sequential attribution order is a project convention selected for
interpretability and reconciliation. It is not a universal accounting rule.
```

Required order-dependence test:

- Run the locked forward order.
- Run at least one reverse-order or alternative-order sensitivity.
- Calculate the change in each attribution bucket.
- If a major driver changes materially, disclose the order effect.

Suggested materiality trigger:

```text
Absolute bucket difference > 5% of total closing ECL movement
```

This is an educational review trigger, not an accounting standard.

## 19.3 What must not be claimed

Do not label this output as:

```text
true opening-to-closing portfolio movement
```

Do not use different vintage cohorts as if they were the same portfolio through time.

Vintage comparison may be included separately as portfolio analysis, not as an accounting movement bridge.

## 19.4 Future upgrade

If a reliable `t-1` snapshot later becomes available, add a true bridge containing:

- New originations.
- Stage transfers.
- Cures.
- Repayments.
- Write-offs.
- Parameter changes.
- Scenario changes.

## 19.5 Senior interpretation

The report must answer:

- Which methodology or assumption caused the largest ECL difference?
- Is the increase driven by staging, risk deterioration or severity?
- How much is caused by macro weighting?
- Which changes are data-backed and which are assumptions?
- Which drivers require management approval?

---

# 19A. Benchmark and Cross-Project Reconciliation

Create:

```text
reports/benchmark_comparison.csv
reports/project6_to_project4_ecl_bridge.csv
reports/project6_to_project4_ecl_bridge.md
```

## 19A.1 Simple benchmark model

Calculate a transparent benchmark on the same eligible population:

```text
Benchmark ECL
= EAD × grade-level observed bad-rate proxy × flat LGD
```

Alternative benchmark:

```text
Benchmark ECL
= EAD × Project 3 12-month PD proxy × flat LGD
```

Compare:

- Total ECL.
- ECL rate.
- ECL by grade.
- Rank ordering.
- Difference percentage.

If weighted Project 4 ECL differs by more than 20% from the selected simple benchmark, the methodology note must explain the main causes. The 20% threshold is a project review trigger, not an accounting standard.

## 19A.2 Mandatory Project 6 bridge

Start from the frozen Project 6 result on the common population, including the baseline expected-loss reference of approximately `$1.02B` where reconciliation confirms the same source version.

Bridge structure:

```text
Project 6 simple EL on common population
+/- Population scope adjustment
+ Stage 2 lifetime-PD uplift
+ Stage 3 treatment adjustment
+ Macro probability-weighting adjustment
- Discounting effect
+/- LGD methodology difference
+/- EAD projection difference
= Project 4 weighted ECL
```

Required explanation:

- Project 6 uses a simpler policy EL framework.
- Project 4 introduces staging, lifetime horizons, scenario weighting and discounting.
- Different numbers are expected and must be reconciled, not forced to match.

## 19A.3 Benchmark limitations

External industry loss rates may be included only as contextual reference because portfolio mix, accounting scope and economic period may not be comparable.

---

# 20. Sensitivity Analysis

Create:

```text
reports/sensitivity_analysis.csv
```

Minimum tests:

1. PD +10%.
2. PD +25%.
3. LGD +5pp.
4. LGD +10pp.
5. EAD +10%.
6. SICR multiplier 3x → 2x.
7. SICR absolute threshold 15% → 10%.
8. Downside weight 25% → 40%.
9. Severe PD multiplier 2.0x → 2.5x.
10. Discount rate ±2pp.
11. No amortisation vs linear amortisation.
12. Manual override of Stage 2 watchlist.

Columns:

- Assumption.
- Base value.
- Sensitivity value.
- Base ECL.
- New ECL.
- Absolute change.
- Percentage change.
- Rank of materiality.
- Management interpretation.

---

# 21. Reverse Stress Testing

Create:

```text
reports/reverse_stress_test.md
```

Question:

```text
What combination of PD, LGD or Stage 2 migration
would cause weighted ECL to exceed the defined risk appetite or buffer?
```

Possible tests:

- Find PD multiplier that increases ECL by 50%.
- Find Stage 2 share that breaches 25%.
- Find LGD level that breaches provision buffer.
- Find combined PD/LGD shock that doubles ECL.

This demonstrates senior risk thinking because it starts from the failure threshold and works backward.

---

# 22. Concentration Analysis

Create:

```text
reports/ecl_concentration_analysis.csv
```

Dimensions:

- Risk grade.
- Loan purpose.
- FICO band.
- DTI band.
- Term.
- Vintage.
- Home ownership.
- PD band.
- Stage.

Metrics:

- Account count.
- Total EAD.
- Weighted ECL.
- ECL rate.
- Share of total ECL.
- Stage 2 share.
- Stage 3 share.
- Downside uplift.
- Risk appetite status.

---

# 23. Management Action Library

Create:

```text
governance/management_action_library.csv
```

Examples:

| Trigger | Investigation | Action | Owner |
|---|---|---|---|
| Stage 2 share breaches | Segment/SICR RCA | Tighten policy, enhanced monitoring | Portfolio Risk |
| Stage 3 increases | Default/vintage review | Collections escalation | Collections |
| Downside ECL >50% uplift | Scenario concentration | Provision buffer review | CRO/CFO |
| ECL concentrated in one segment | Segment analysis | Limit exposure | Credit Policy |
| Calibration gap breaches | PD review | Recalibrate or overlay | Model Risk |
| LGD deterioration | Recovery review | Collections/recovery action | Recovery Team |
| Missing data >5% | Data RCA | Data remediation and release hold | Data Owner |

---

# 24. Model Validation Framework

Create:

```text
validation/validation_checks.csv
validation/validation_report.md
```

## 24.1 Data validation

- File exists.
- Required columns exist.
- Unique key.
- Row-count reconciliation.
- Missingness.
- Range checks.
- Date consistency.
- Exposure consistency.
- Default/status consistency.

## 24.2 Methodology validation

- Stage hierarchy applied correctly.
- Stage 3 override before Stage 2.
- Marginal PD sums to lifetime PD.
- Stage 1 horizon capped at 12 months.
- Stage 2 horizon equals remaining maturity.
- Scenario weights sum to 100%.
- Discount factors valid.
- ECL non-negative.
- ECL does not exceed EAD unless explicitly justified.
- Severe ECL ≥ downside ECL in aggregate.
- Downside ECL ≥ base ECL in aggregate.
- Base ECL ≥ upside ECL in aggregate.

## 24.3 Reconciliation

- Python vs Excel difference <0.1%.
- Account-level sum equals aggregate report.
- Scenario weighted ECL equals weighted components.
- Stage summary equals account-level counts.
- Segment total equals portfolio total.

## 24.4 Negative tests

- Missing PD.
- PD <0.
- PD >1.
- LGD >1.
- Negative EAD.
- Remaining maturity negative.
- Scenario weight mismatch.
- Invalid stage.
- Missing EIR.
- Duplicate loan ID.

## 24.5 Validation target

```text
All critical checks PASS.
Warnings must have documented owner, reason and action.
No unresolved FAIL before recruiter/public release.
```

---

# 25. Independent Review Checklist

Create:

```text
validation/independent_review_checklist.csv
```

Questions:

- Is the business objective clear?
- Is the population appropriate?
- Are proxies disclosed?
- Are Stage criteria reproducible?
- Are assumptions justified?
- Are scenario weights documented?
- Are outputs reconciled?
- Are limitations visible?
- Are recommendations consistent?
- Does README avoid overclaim?
- Can a reviewer rerun the package?
- Are all files version controlled?

---

# 26. Excel Model Design

File:

```text
excel/Project4_IFRS9_Style_ECL_Model.xlsx
```

Required MVP/Gold sheets — maximum 13 tabs:

1. `00_Read_Me`
2. `01_Input_Data`
3. `02_Assumptions_DQ`
4. `03_SICR_Stage`
5. `04_PD_Term_Structure`
6. `05_LGD_EAD_Discount`
7. `06_ECL_Engine`
8. `07_Sensitivity_Stress`
9. `08_Assumption_Change_Bridge`
10. `09_Segment_Concentration`
11. `10_Risk_Appetite`
12. `11_Reconciliation_Validation`
13. `12_Dashboard_Notes`

`06_ECL_Engine` must contain base, upside, downside, severe and probability-weighted ECL rather than splitting them across three separate sheets.

## 26.1 Excel controls

- Input cells clearly separated.
- Assumptions centralized.
- No hard-coded assumptions in calculation areas.
- Formula cells protected where practical.
- Reconciliation status visible.
- Error checks.
- No `#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, `#N/A`.
- Every total traceable.
- Sheet purpose documented.
- Workbook scope cannot exceed 13 sheets without a documented change request.

---

# 27. Python Automation Design

Folder:

```text
scripts/
```

Seven main scripts:

```text
01_load_validate_and_reconcile.py
02_build_pd_and_stage.py
03_build_lgd_ead_discount.py
04_calculate_ecl_scenarios.py
05_build_sensitivity_movement_and_benchmarks.py
06_generate_excel_and_management_reports.py
07_validate_final_outputs.py
```

## 27.1 Pipeline order

```text
Load
→ Validate
→ Reconcile population
→ Build origination/current PD proxies
→ Assign stage
→ Build marginal PD
→ Apply LGD/EAD/discount
→ Calculate scenarios
→ Weight scenarios
→ Build sensitivities and assumption bridge
→ Reconcile with Project 6 and benchmark
→ Generate Excel/reports
→ Final validation
```

## 27.2 Logging — scope-controlled

Use Python's built-in `logging` module.

Required output:

```text
logs/project4_pipeline.log
```

The log records:

- Timestamp.
- Script/step.
- Input path.
- Output path.
- Row count.
- Status.
- Warning/error message.
- Runtime.
- Version/run ID.

Do not build three separate production-style logging databases for the MVP.

Structured validation remains in:

```text
validation/validation_checks.csv
validation/validation_report.md
```

---

# 28. Governance File Pack

Required:

```text
governance/
├── assumption_register.csv
├── risk_appetite_register.csv
├── methodology_change_log.csv
├── model_use_register.csv
├── owner_approver_matrix.csv
├── exception_register.csv
├── management_action_library.csv
├── audit_evidence_checklist.csv
└── monitoring_plan.csv
```

## 28.1 Owner and approver matrix

Suggested roles:

- Model Owner: Credit Risk Analytics.
- Data Owner: Data Governance.
- Business Owner: Credit Risk.
- Validation: Independent Model Risk.
- Finance Reviewer: Finance/Provisioning.
- Scenario Owner: Economics/Risk.
- Approver: Risk Committee.
- Implementation Owner: Risk Systems/IT.

In the portfolio, these are simulated role assignments.

---

# 29. Monitoring Plan

Create:

```text
governance/monitoring_plan.csv
```

Metrics:

- Total ECL.
- ECL rate.
- Stage distribution.
- Stage 2 inflow.
- Stage 3 inflow.
- Average PD.
- Average LGD.
- Average EAD.
- Scenario uplift.
- Calibration gap.
- PSI.
- Missing critical data.
- Override rate.
- Top-segment concentration.
- Reconciliation status.

Cadence:

- Monthly portfolio monitoring.
- Quarterly scenario review.
- Quarterly assumption review.
- Annual methodology review.
- Event-driven review after material policy or macro change.

---

# 30. Risk Committee Memo

Create:

```text
reports/risk_committee_memo.md
```

Structure:

1. Executive conclusion.
2. Portfolio ECL.
3. Stage composition.
4. Major movements.
5. Macro impact.
6. Concentration.
7. Risk appetite breaches.
8. Key assumptions.
9. Limitations.
10. Recommended actions.
11. Decision required from Committee.

The memo must answer:

```text
What happened?
Why?
How material?
What could happen next?
What action is required?
Who owns the action?
By when?
```

---

# 31. Recruiter Summary

Create:

```text
recruiter_summary.md
```

One-page structure:

- Problem.
- Data.
- Methodology.
- Outputs.
- Validation.
- Key finding.
- Recommendation.
- Limitation.
- Skills demonstrated.

---

# 32. Folder Structure

```text
04_IFRS9StyleECLStressTesting/
├── README.md
├── business_question.md
├── recruiter_summary.md
├── limitation_note.md
├── change_log.md
├── data_contract/
│   ├── p4_input_contract.csv
│   ├── p4_data_availability_check.md
│   └── population_reconciliation.csv
├── data/
│   ├── sample/
│   └── project4_ecl_input.csv.gz
├── methodology/
│   ├── methodology_note_ifrs9_style.md
│   ├── sicr_stage_logic.md
│   ├── pd_term_structure_note.md
│   ├── lgd_ead_methodology.md
│   └── macro_scenario_methodology.md
├── scenarios/
│   ├── macro_scenario_register.csv
│   └── scenario_governance_register.csv
├── outputs/
│   ├── ecl_account_level.csv.gz
│   ├── ecl_by_stage.csv
│   ├── ecl_by_segment.csv
│   ├── scenario_ecl_summary.csv
│   ├── stage_allocation_summary.csv
│   ├── sicr_trigger_summary.csv
│   └── risk_appetite_status.csv
├── reports/
│   ├── assumption_change_ecl_bridge.csv
│   ├── sensitivity_analysis.csv
│   ├── ecl_concentration_analysis.csv
│   ├── stress_testing_report.md
│   ├── reverse_stress_test.md
│   ├── benchmark_comparison.csv
│   ├── project6_to_project4_ecl_bridge.csv
│   ├── project6_to_project4_ecl_bridge.md
│   └── risk_committee_memo.md
├── governance/
│   ├── assumption_register.csv
│   ├── p4_risk_appetite_register.csv
│   ├── owner_approver_matrix.csv
│   ├── management_action_library.csv
│   ├── monitoring_plan.csv
│   ├── exception_register.csv
│   └── audit_evidence_checklist.csv
├── validation/
│   ├── validation_checks.csv
│   ├── validation_report.md
│   └── independent_review_checklist.csv
├── scripts/
│   ├── 01_load_validate_and_reconcile.py
│   ├── 02_build_pd_and_stage.py
│   ├── 03_build_lgd_ead_discount.py
│   ├── 04_calculate_ecl_scenarios.py
│   ├── 05_build_sensitivity_movement_and_benchmarks.py
│   ├── 06_generate_excel_and_management_reports.py
│   └── 07_validate_final_outputs.py
├── excel/
│   └── Project4_IFRS9_Style_ECL_Model.xlsx
└── logs/
    └── project4_pipeline.log
```

---

# 33. MVP vs Full Build

## 33.1 MVP

Must include:

- Input contract.
- Data availability.
- Assumption register.
- Stage logic.
- 12M and lifetime ECL.
- Three weighted scenarios.
- Severe stress.
- Excel.
- Python.
- Validation.
- Sensitivity.
- Risk Committee memo.
- Limitation note.

## 33.2 Full version

Adds:

- Assumption-change bridge.
- Project 6 to Project 4 ECL bridge.
- Benchmark comparison.
- Reverse stress.
- Concentration.
- Monitoring.
- Risk appetite.
- Independent review.
- Governance registers.
- Automated pipeline.
- Dashboard.
- Portable package.
- Recruiter summary.

---

# 34. Bronze, Silver and Gold Definition of Done

## Bronze

- Inputs load.
- Stage logic runs.
- Base ECL calculates.
- No critical formula error.
- README exists.

## Silver

- Scenarios.
- Weighted ECL.
- Sensitivity.
- Excel/Python reconciliation.
- Validation PASS.
- Limitation note.
- Risk Committee memo.

## Gold

- Assumption-change bridge.
- Project 6 to Project 4 ECL bridge.
- Benchmark comparison.
- Reverse stress.
- Risk appetite.
- Concentration.
- Monitoring.
- Governance pack.
- Independent review checklist.
- Portable ZIP.
- Recruiter-ready summary.
- No unresolved critical findings.

Target:

```text
Project 4 must reach Gold before being marked DONE.
```

---

# 35. Acceptance Criteria

## Data

```text
[ ] Input contract complete
[ ] Population reconciled
[ ] Required fields available or transparently proxied
[ ] Critical missing-data rate within documented threshold
[ ] No duplicate loan IDs
```

## Methodology

```text
[ ] Stage hierarchy documented
[ ] SICR criteria documented
[ ] Marginal PD term structure works
[ ] Stage 1 uses 12M horizon
[ ] Stage 2 uses remaining lifetime
[ ] Stage 3 treatment documented
[ ] LGD/EAD/EIR assumptions justified
```

## Scenarios

```text
[ ] Upside/base/downside weights sum to 100%
[ ] Severe scenario separate
[ ] Downside ECL >= Base ECL
[ ] Severe ECL >= Downside ECL
[ ] Scenario rationale documented
```

## Outputs

```text
[ ] Account-level ECL output
[ ] ECL by stage
[ ] ECL by segment
[ ] Scenario summary
[ ] Sensitivity analysis
[ ] Stress report
[ ] Assumption-change ECL bridge
[ ] Project 6 to Project 4 ECL bridge
[ ] Benchmark comparison
[ ] Risk appetite status
```

## Validation

```text
[ ] Python vs Excel difference <0.1%
[ ] Account-level sum reconciles to aggregate
[ ] All critical checks PASS
[ ] Negative tests PASS
[ ] No unresolved formula errors
```

## Governance

```text
[ ] Assumption register complete
[ ] Change log complete
[ ] Owner/approver matrix complete
[ ] Monitoring plan complete
[ ] Limitation note visible
[ ] Audit evidence checklist complete
```

## Recruiter readiness

```text
[ ] README understandable in 90 seconds
[ ] Recruiter summary one page
[ ] Risk Committee memo non-technical
[ ] No production overclaim
[ ] ZIP portable
[ ] Scripts rerunnable
```

---

# 36. Build Phases

## Phase 0 — Scope and data readiness

Deliver:

- `business_question.md`
- `p4_input_contract.csv`
- `p4_data_availability_check.md`
- `population_reconciliation.csv`
- `limitation_note.md`
- `origination_current_pd_decision.md`
- `status_multiplier_calibration_decision.md`
- `ecl_movement_approach_decision.md`
- `project6_reconciliation_scope.md`

Exit condition:

```text
No coding before required fields and proxy rules are locked.
```

## Phase 1 — Methodology lock

Deliver:

- SICR logic.
- PD term structure.
- LGD/EAD method.
- Discounting method.
- Scenario framework.
- Assumption register.

Exit condition:

```text
Every formula, threshold and proxy has an owner, justification and limitation.
Origination/current PD handling, constant-EAD base case and assumption-change
bridge are explicitly locked.
```

### Phase 1 quantitative exit gate

Before the core ECL engine is allowed to run, produce:

```text
validation/phase1_methodology_gate.csv
validation/phase1_methodology_gate.md
```

Required checks:

```text
[ ] Relative-SICR eligible account percentage is measured and documented.
[ ] The expected eligibility range is data-driven; no fixed target is imposed solely because snapshot data is used.
[ ] Pre-engine Stage 3 share is estimated using only valid reporting-date credit-impaired indicators.
[ ] Future-outcome bad_flag is excluded from reporting-date Stage 3 estimation unless temporally valid.
[ ] Pre-engine Stage 2 share is estimated separately for each available trigger set.
[ ] Sum(EAD proxy) reconciles to the selected source-exposure basis within 5%, or the variance is explained and approved.
[ ] Estimated Stage 2/3 shares, trigger counts and exception counts are documented before engine execution.
```

Post-engine early-warning control:

```text
If actual Stage 2 or Stage 3 share differs from the pre-engine estimate
by more than 5 percentage points, stop the pipeline and investigate
population, date alignment, trigger hierarchy and leakage.
```

The `<30% relative-SICR eligibility` and `20–25% Stage 3 share` figures may be recorded as initial hypotheses only if supported by the Phase 0 data audit. They must not be treated as mandatory expected results.

## Phase 2 — Core engine

Deliver:

- Account-level Stage.
- PD curves.
- LGD/EAD.
- Base ECL.
- Scenario ECL.
- Weighted ECL.

Exit condition:

```text
Account-level output is non-empty and reconciles.
```

## Phase 3 — Stress, sensitivity, benchmark and attribution

Deliver:

- Sensitivity.
- Severe stress.
- Reverse stress.
- Assumption-change ECL bridge.
- Project 6 to Project 4 ECL bridge.
- Simple benchmark comparison.
- Concentration analysis.

Exit condition:

```text
Management can identify the main risk drivers.
```

## Phase 4 — Excel and reporting

Deliver:

- Excel model.
- Risk Committee memo.
- Recruiter summary.
- Dashboard.
- Management action library.

Exit condition:

```text
Technical and non-technical outputs tell the same story.
```

## Phase 5 — Validation and governance

Deliver:

- Validation checks.
- Validation report.
- Independent review checklist.
- Monitoring plan.
- Risk appetite.
- Change log.
- Audit evidence.

Exit condition:

```text
No unresolved critical FAIL.
```

## Phase 6 — Packaging

Deliver:

- Portable ZIP.
- Relative paths.
- Sample data.
- Quick validation mode.
- Full rebuild instructions.
- Final README.

Exit condition:

```text
Reviewer can understand and validate the package without the author's machine.
```

---

# 37. Recommended Build Order

```text
1. Scope
2. Input contract
3. Data availability
4. Assumption register
5. Lock origination/current PD treatment
6. Lock EAD projection and movement methodology
7. Population build
8. Stage allocation
9. PD term structure
10. LGD/EAD/discounting
11. Scenario ECL
12. Sensitivity and stress
13. Assumption-change attribution
14. Project 6 bridge and benchmark
15. Excel
16. Management reporting
17. Validation
18. Governance
19. Packaging
```

---

# 38. Senior Interview Questions the Project Must Answer

1. Why is Stage 2 lifetime ECL not simply PD × LGD × EAD?
2. How did you approximate marginal PD?
3. What is the difference between origination PD and current PD?
4. What triggers SICR?
5. Why can Stage 2 increase even when no default occurs?
6. How did you avoid double counting PD across periods?
7. How did you derive EAD without a contractual amortisation table?
8. Why did you choose the LGD assumption?
9. How do macro scenarios affect PD and LGD?
10. Why is severe stress not probability-weighted?
11. What explains the ECL movement?
12. Which assumption is most material?
13. How would a production model differ?
14. How would Risk Committee use the result?
15. When would you recalibrate or override the model?
16. What data is missing?
17. What control would prevent incorrect staging?
18. How would you validate the model independently?
19. How would you reconcile Finance and Risk numbers?
20. What would trigger escalation?

---

# 39. CV Positioning

Possible CV bullet:

```text
Built an IFRS 9-style ECL and credit stress-testing framework using
Project 3-derived PD estimates, account-level staging, marginal lifetime PD,
LGD/EAD proxies, probability-weighted macro scenarios, sensitivity analysis,
reverse stress testing, Excel/Python reconciliation and risk-governance controls.
```

Alternative business-focused bullet:

```text
Translated credit-risk model outputs into Stage 1/2/3 expected-loss,
scenario and stress views, identifying key ECL drivers, segment concentration,
risk-appetite breaches and management actions through a controlled
Excel/Python reporting framework.
```

---

# 40. Immediate Next Action

Do not begin with the Excel workbook or ECL calculation script.

Create and lock these eight files first:

```text
01_project4_scope.md
02_p4_input_contract.csv
03_p4_data_availability_check.md
04_origination_current_pd_decision.md
05_status_multiplier_calibration_decision.md
06_ead_projection_decision.md
07_ecl_movement_approach_decision.md
08_methodology_note_ifrs9_style.md
09_assumption_register.csv
10_project6_reconciliation_scope.md
11_phase1_methodology_gate_spec.md
```

The first decision gates are:

```text
1. Can a defensible reporting-date current PD proxy be created without target leakage?
2. Can status multipliers be calibrated from a date-aligned forward outcome, or must they remain illustrative?
3. What share of accounts is eligible for relative SICR?
4. Is constant EAD accepted as the MVP base, with amortisation as sensitivity?
5. Is the movement output correctly described as an assumption-change bridge?
6. Is the SICR primary-trigger hierarchy locked, with overlap reported separately?
7. Is the Project 6 common-population reconciliation defined before calculation?
8. Are the Phase 1 quantitative gate thresholds and stop conditions documented?
```

No core ECL code should be written until these decisions are documented and reviewed.

---

# 41. Final Project Standard

Project 4 is considered successful only if it demonstrates:

```text
Technical correctness
+ transparent proxy use
+ forward-looking scenario thinking
+ portfolio interpretation
+ validation
+ governance
+ management action
+ honest limitation
```

The project must not be judged only by whether an ECL number was produced.

The real senior-level outcome is:

> A reviewer can understand where the ECL came from, what assumptions drive it, how it changes under stress, what can go wrong, and what management should do next.


---

# 42. Version 1.2 Final Change Summary

This final pre-build revision adopts the following review findings:

| Review point | Decision |
|---|---|
| Origination PD ambiguity | Project 3 PD remains an origination-risk proxy; relative SICR is conditional |
| Status multiplier justification | Calibrate from date-aligned forward outcomes where possible; otherwise illustrative only |
| Status-field leakage | Terminal/final loan status cannot create current PD in the primary layer |
| EAD projection | Constant current EAD remains MVP base; amortisation is sensitivity or later upgrade |
| One-snapshot movement | Same-population assumption-change bridge retained |
| Attribution order | Staging precedes PD; order is disclosed as a convention and reverse-order tested |
| SICR trigger overlap | Report mutually exclusive primary trigger plus non-additive all-trigger overlap |
| Benchmark comparison | Simple benchmark and Project 6 bridge remain mandatory |
| Discounting | Reporting-date discounting and EIR hierarchy retained |
| Stage 3 LGD | Recovery calibration preferred; 80% fallback with 70/80/90% sensitivity |
| Excel scope | Capped at 13 sheets |
| Logging scope | One Python log plus structured validation outputs |
| Phase 1 exit gate | Quantitative pre-engine estimates, EAD reconciliation and >5pp stop rule added |

Final build authorization:

```text
Project 4 may begin Phase 0 and input exploration.
The core ECL engine may begin only after the Phase 1 quantitative gate passes.
```

# 43. Reference Basis

The methodology should be read consistently with the following principles from IFRS 9 supporting material:

- Lifetime expected credit losses are recognised when credit risk has increased significantly since initial recognition.
- Expected credit losses reflect probability-weighted cash shortfalls and the time value of money.
- Expected losses are discounted using the effective interest rate or an appropriate approximation.

The portfolio implementation remains an educational proxy framework and must not be represented as authoritative accounting advice.
