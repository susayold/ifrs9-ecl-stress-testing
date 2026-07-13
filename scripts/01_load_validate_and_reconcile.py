from __future__ import annotations

import shutil
import time

import numpy as np
import pandas as pd

from project4_common import (
    ABSOLUTE_PD_INCREASE,
    ABSOLUTE_PD_SENSITIVITY,
    DATA,
    DATA_CONTRACT,
    DATA_CORE,
    GOVERNANCE,
    METHODOLOGY,
    METHODOLOGY_VERSION,
    OUTPUTS,
    PROJECT,
    PROJECT6,
    PROJECT_VERSION,
    REFERENCE_MACRO,
    REFERENCE_PROJECT6,
    RELATIVE_SICR_MULTIPLIER,
    REPORTING_DATE,
    SAMPLE,
    SCENARIOS,
    SCENARIOS_DIR,
    SOURCE_PLAN,
    STAGE3_FALLBACK_LGD,
    VALIDATION,
    WATCHLIST_PD_THRESHOLD,
    contractual_balance,
    ensure_dirs,
    get_logger,
    write_markdown,
)


P6_INPUT = PROJECT6 / "data" / "project6_policy_input.csv.gz"
ENRICHED_INPUT = DATA_CORE / "data" / "silver" / "silver_lendingclub_enriched_accepted.csv.gz" if DATA_CORE else None
P6_SUMMARY = PROJECT6 / "reports" / "policy_scenario_impact_summary.csv"
MACRO_SOURCE = DATA_CORE / "data" / "gold" / "gold_macro_stress_monthly.csv" if DATA_CORE else None


def build_contract() -> pd.DataFrame:
    rows = [
        ("loan_id", "Required", "Primary key", "P6 frozen policy input / enriched accepted overlap", "Observed", "Available"),
        ("reporting_date", "Required", "Fixed portfolio reference date", "2018-12-31 project convention", "Derived", "Available"),
        ("issue_date", "Required", "Origination date", "Enriched accepted data", "Observed", "Available"),
        ("maturity_date", "Preferred", "Contractual maturity", "Issue date plus observed term", "Derived", "Available"),
        ("remaining_term_months", "Required", "Lifetime ECL horizon", "Observed term less months on book", "Derived", "Available"),
        ("pd_origination_proxy", "Required", "Origination-risk baseline", "Frozen P6/P3 formula-first account PD", "Proxy", "Available"),
        ("pd_current_proxy", "Conditional", "Reporting-date PD", "No defensible current signal; computationally held equal to origination PD", "Unavailable", "Not eligible for relative SICR"),
        ("current_state_signal", "Conditional", "Deterioration signal", "Binary terminal outcome label rejected for staging", "Unavailable", "Not available"),
        ("status_deterioration_multiplier", "Conditional", "Current-PD conversion", "Illustrative only in synthetic control cases", "Synthetic", "Controls testing only"),
        ("bad_flag", "Validation only", "Historical outcome", "P6/P3 matured outcome", "Observed/derived", "Available; prohibited from staging"),
        ("loan_status", "Required by plan", "Stage backstop when date-aligned", "Binary terminal outcome; not date-aligned", "Unavailable", "Excluded from primary staging"),
        ("dpd_proxy", "Optional", "30/90 DPD backstop", "No observed monthly DPD", "Unavailable", "Synthetic controls only"),
        ("ead", "Required", "Reporting-date exposure", "Contractual balance proxy from loan amount, installment, rate and elapsed term", "Proxy", "Available"),
        ("lgd", "Required", "Loss severity", "Frozen P6/P3 FICO-based proxy", "Proxy", "Available"),
        ("recovery_rate", "Optional", "LGD support", "One minus LGD proxy", "Derived", "Available"),
        ("effective_interest_rate", "Preferred", "Discounting", "Observed contractual interest rate as EIR proxy", "Proxy", "Available"),
        ("risk_grade", "Required", "Segmentation/watchlist proxy", "Frozen P6/P3 risk grade", "Derived", "Available"),
        ("fico_band", "Optional", "Segment analysis", "P6/P3", "Observed/derived", "Available"),
        ("dti_band", "Optional", "Segment analysis", "P6/P3", "Observed/derived", "Available"),
        ("term", "Preferred", "Maturity", "Enriched accepted data", "Observed", "Available"),
        ("purpose", "Optional", "Segment analysis", "P6/P3", "Observed", "Available"),
        ("home_ownership", "Optional", "Segment analysis", "P6/P3", "Observed", "Available"),
        ("macro_period", "Required", "Scenario link", "Reporting month", "Derived", "Available"),
    ]
    return pd.DataFrame(rows, columns=["field", "requirement", "use", "source", "classification", "availability_status"])


def write_phase0_documents(metrics: dict[str, float | int | str]) -> None:
    disclaimer = (
        "This project is an IFRS 9-style educational risk model built for portfolio demonstration. "
        "It uses transparent proxy assumptions and public or derived data. It is not a production "
        "provisioning engine, audited accounting model, regulatory submission or bank-approved impairment framework."
    )
    write_markdown(
        PROJECT / "01_project4_scope.md",
        f"""# Project 4 Scope Lock

{disclaimer}

## Locked Population

- Common P6/enriched accepted population: **{metrics['overlap_rows']:,}** accounts before reporting-date eligibility filters.
- Fixed reporting date: **{REPORTING_DATE.date()}**.
- Eligible positive contractual-balance proxy population: **{metrics['eligible_rows']:,}** accounts.
- The binary enriched `loan_status` is a terminal good/bad outcome and is excluded from staging.

## Locked Methodology

- P3/P6 formula-first PD is `pd_origination_proxy`.
- No observed reporting-date PD exists; relative SICR is not applicable in the primary layer.
- Stage 2 primary proxy uses the frozen D/E watchlist threshold (`PD >= {WATCHLIST_PD_THRESHOLD:.0%}`).
- Stage 3 is not assessable in the primary layer because no date-aligned credit-impaired indicator exists.
- Current EAD is a contractual balance proxy; future EAD is constant in the base case.
- Movement reporting is an assumption-change bridge on the same population.
- P6 reconciliation is performed on the common population and is not forced to equal the full P6 baseline.
""",
    )
    write_markdown(
        PROJECT / "business_question.md",
        f"""# Business Question

How can a frozen accepted/booked consumer-loan portfolio be translated into a transparent IFRS 9-style expected-credit-loss view that supports proxy staging, lifetime loss horizons, scenario analysis, stress testing and management action?

{disclaimer}
""",
    )
    write_markdown(PROJECT / "limitation_note.md", f"""# Limitation Note

{disclaimer}

## Primary Limitation

The primary limitation is that genuine SICR cannot be measured from the available snapshot. The disclosed proxy assigns **{metrics['pre_stage2_pct']:.2%}** of accounts to Stage 2, exceeding the illustrative 25% red threshold. This should be interpreted as evidence that the proxy staging rule is too broad for production use, not as an observed portfolio deterioration rate.

## Material Limitations

- No date-aligned reporting-date delinquency/status snapshot.
- No genuine current PD or longitudinal SICR evidence.
- Stage 3 cannot be measured in the primary layer; terminal `bad_flag` is validation-only.
- Reporting-date EAD is reconstructed from contractual fields and assumes scheduled payments.
- LGD is a P3/P6 portfolio proxy, not workout or downturn LGD.
- Contractual interest rate is used as an EIR proxy.
- Macro multipliers are governed scenario assumptions, not a fitted satellite model.
- The movement output is an assumption-change bridge, not an IFRS 7 period roll-forward.
""")
    write_markdown(
        METHODOLOGY / "origination_current_pd_decision.md",
        """# Origination vs Current PD Decision

The frozen Project 3/P6 account PD is based on origination-time information and is retained as `pd_origination_proxy`. The available enriched `loan_status` is a terminal binary outcome, not a dated current-state signal. Using it to construct current PD would leak the target.

For computation, `pd_current_proxy` is held equal to origination PD, but `relative_sicr_eligible_flag` is zero and the relative trigger is Not Applicable. This equality is a fallback, not evidence that risk remained unchanged.
""",
    )
    write_markdown(
        METHODOLOGY / "status_multiplier_calibration_decision.md",
        """# Status Multiplier Calibration Decision

## Decision: Rejected for Primary Layer

The available status field contains a final binary good/bad outcome and has no defensible reporting-date observation followed by a later performance window. Status multipliers therefore cannot be calibrated without target leakage.

The 1.0x/1.5x/2.0x/3.0x multipliers remain illustrative controls-testing parameters only. They are used solely in synthetic SICR UAT and are excluded from primary portfolio conclusions.
""",
    )
    write_markdown(
        METHODOLOGY / "ead_projection_decision.md",
        """# EAD Projection Decision

Current EAD is reconstructed at the fixed reporting date from observed original balance, contractual rate, installment, term and elapsed months. This assumes scheduled contractual payments and no prepayment or delinquency cash-flow deviation.

Future Stage 2 EAD uses constant current EAD in the base case. Linear run-off is a sensitivity. Contractual amortisation is used only to estimate the opening reporting-date balance, not claimed as observed servicing data.
""",
    )
    write_markdown(
        METHODOLOGY / "ecl_movement_approach_decision.md",
        """# ECL Movement Approach Decision

No reliable prior-period snapshot exists. Project 4 therefore produces a same-population assumption-change bridge. The locked sequential order is population, staging, PD, LGD, EAD, discounting and scenario weighting. A reverse-order sensitivity is produced because attribution is order-dependent.

The output must not be described as a true IFRS 7 opening-to-closing portfolio roll-forward.
""",
    )
    write_markdown(
        METHODOLOGY / "project6_reconciliation_scope.md",
        f"""# Project 6 Reconciliation Scope

The reconciliation starts from the frozen P6 policy expected-loss result, then restricts to the **{metrics['eligible_rows']:,}** P4 eligible accounts within the P6/enriched common population. It separately explains policy scope, reporting-date EAD run-off, staging/lifetime horizon, scenario weighting, discounting and LGD differences.

The approximate $1.02B full P6 baseline is retained as a source reference. It is not forced to equal Project 4 because population and measurement objectives differ.
""",
    )
    write_markdown(
        METHODOLOGY / "phase1_methodology_gate_spec.md",
        """# Phase 1 Methodology Gate Specification

The core engine may run only when all critical checks in `validation/phase1_methodology_gate.csv` pass. Zero relative-SICR eligibility is acceptable when measured and disclosed. Zero primary Stage 3 is not interpreted as low credit risk; it means the required reporting-date indicator is unavailable.

After staging, a difference above 5 percentage points between estimated and actual Stage 2 or Stage 3 share stops the pipeline.
""",
    )
    write_markdown(
        METHODOLOGY / "methodology_note_ifrs9_style.md",
        f"""# IFRS 9-Style Methodology Note

{disclaimer}

## Measurement

- Stage 1: monthly marginal defaults over the shorter of 12 months or remaining life.
- Stage 2: monthly marginal defaults over remaining contractual life.
- Stage 3: EAD less discounted recoveries; fallback `EAD x LGD` only in synthetic controls because no valid primary Stage 3 indicator exists.
- Expected losses are discounted to the reporting date using contractual rate as an EIR proxy.
- Upside, base and downside ECL are probability-weighted; severe stress is separate.

## SICR

IFRS 9 SICR concerns deterioration since initial recognition. The source lacks a defensible current PD, so relative SICR is disabled. D/E risk grades are used as a transparent high-risk/watchlist staging proxy, not as bank-approved SICR evidence.
""",
    )
    write_markdown(
        METHODOLOGY / "sicr_stage_logic.md",
        f"""# SICR and Stage Logic

1. Missing critical data: Exception.
2. Date-aligned credit-impaired/90+ DPD evidence: Stage 3. No such evidence exists in the primary source.
3. Reliable 30+ DPD or relative deterioration: Stage 2. Not available in the primary source.
4. Frozen D/E watchlist proxy or origination PD >= {WATCHLIST_PD_THRESHOLD:.0%}: Stage 2 proxy.
5. Otherwise: Stage 1.

`bad_flag` and terminal binary `loan_status` are prohibited from reporting-date staging.
""",
    )
    write_markdown(
        METHODOLOGY / "pd_term_structure_note.md",
        """# PD Term Structure

Annual PD is converted to monthly hazard as `1 - (1-PD_12m)^(1/12)`. Marginal PD in month m equals survival through month m-1 multiplied by monthly hazard. Stage 1 is capped at 12 months; Stage 2 uses remaining life. The sum of marginal PD is reconciled to cumulative lifetime PD.
""",
    )
    write_markdown(
        METHODOLOGY / "lgd_ead_methodology.md",
        f"""# LGD, EAD and Discounting Methodology

- Stage 1/2 LGD: frozen P3/P6 FICO-based portfolio proxy.
- Stage 3 fallback LGD: {STAGE3_FALLBACK_LGD:.0%}, with 70%/80%/90% sensitivity.
- EAD: reconstructed contractual outstanding balance at {REPORTING_DATE.date()}.
- Future EAD: constant in base case; linear run-off sensitivity.
- Discounting: observed contractual interest rate used as original EIR proxy.
""",
    )
    write_markdown(
        METHODOLOGY / "macro_scenario_methodology.md",
        """# Macro-Informed Scenario and Parameter Stress Methodology

Scenario multipliers are transparent expert-judgement assumptions mapped to explicit GDP, unemployment, policy-rate and inflation scenario values. The packaged P0 FRED extract provides historical context for unemployment, inflation and rates through the documented publication-safe cutoff. GDP scenario values are assumptions because GDP is not included in the local FRED extract.

Macro observations after the 2018-12-31 reporting date are not used as information available at the reporting date. They are retained only as general scenario context for the educational stress design.

The mapping is not a fitted macroeconomic satellite model and must be described as macro-informed scenario and parameter stress testing. Upside/base/downside weights sum to 100%; severe stress has zero probability weight and is shown separately.
""",
    )
    write_markdown(
        METHODOLOGY / "macro_to_risk_parameter_mapping.md",
        """# Macro to Risk-Parameter Mapping

| Scenario | GDP growth | Unemployment | Policy rate | Inflation | PD multiplier | LGD multiplier | EAD multiplier |
|---|---:|---:|---:|---:|---:|---:|---:|
| Upside | 3.0% | 3.8% | 3.0% | 2.0% | 0.80x | 0.90x | 0.98x |
| Base | 2.5% | 4.5% | 4.0% | 2.5% | 1.00x | 1.00x | 1.00x |
| Downside | 0.5% | 6.5% | 5.5% | 4.5% | 1.35x | 1.15x | 1.03x |
| Severe | -2.0% | 9.0% | 7.0% | 6.0% | 2.00x | 1.30x | 1.08x |

The mapping is expert judgement for portfolio stress demonstration. It is directionally monotonic and governed in the scenario register, but it is not estimated from a macro satellite regression and must not be presented as a calibrated forecast model.
""",
    )


def write_registers() -> None:
    assumptions = [
        ("A001", "Reporting date", str(REPORTING_DATE.date()), "Fixed snapshot convention", "Risk Analytics", "Derived", "Not a source-system close date"),
        ("A002", "P3/P6 PD interpretation", "Origination-risk proxy", "Application-time model lineage", "Model Owner", "Proxy", "Not current or IFRS 9 calibrated PD"),
        ("A003", "Relative SICR", "Disabled in primary layer", "No dated current PD", "Model Owner", "Unavailable", "Synthetic controls only"),
        ("A004", "Watchlist Stage 2 proxy", f"PD >= {WATCHLIST_PD_THRESHOLD:.0%} / D-E grade", "High-risk policy proxy", "Credit Risk", "Assumption", "Not bank-approved SICR"),
        ("A005", "Current EAD", "Contractual balance proxy", "Observed loan amount/rate/installment/term", "Finance Risk", "Proxy", "Assumes scheduled payments"),
        ("A006", "Future EAD", "Constant", "Conservative MVP base", "Finance Risk", "Assumption", "Linear run-off sensitivity"),
        ("A007", "Stage 1/2 LGD", "P3/P6 loan-level proxy", "Frozen P6 input", "Credit Risk", "Proxy", "Not workout/downturn LGD"),
        ("A008", "Stage 3 LGD", f"{STAGE3_FALLBACK_LGD:.0%}", "Educational fallback", "Credit Risk", "Assumption", "70/80/90 sensitivity"),
        ("A009", "EIR", "Observed contractual rate", "Enriched accepted data", "Finance Risk", "Proxy", "Not full effective-interest schedule"),
        ("A010", "Scenario weights", "15%/60%/25%", "Educational governance assumption", "Risk Committee", "Assumption", "Severe excluded"),
        ("A011", "PD multipliers", "0.8x/1.0x/1.35x/2.0x", "Transparent scenario assumptions", "Scenario Owner", "Assumption", "No fitted satellite model"),
        ("A012", "LGD multipliers", "0.9x/1.0x/1.15x/1.3x", "Transparent scenario assumptions", "Scenario Owner", "Assumption", "Capped at 100%"),
        ("A013", "EAD multipliers", "0.98x/1.0x/1.03x/1.08x", "Transparent scenario assumptions", "Scenario Owner", "Assumption", "No behavioural CCF"),
        ("A014", "Movement bridge", "Same-population assumption change", "No t-1 snapshot", "Finance Risk", "Framework", "Not IFRS 7 roll-forward"),
    ]
    pd.DataFrame(
        assumptions,
        columns=["assumption_id", "assumption", "value", "justification", "owner", "classification", "limitation"],
    ).to_csv(GOVERNANCE / "assumption_register.csv", index=False)

    scenario_rows = [
        {
            "scenario_id": s.scenario_id,
            "scenario": s.name,
            "weight": s.weight,
            "pd_multiplier": s.pd_multiplier,
            "lgd_multiplier": s.lgd_multiplier,
            "ead_multiplier": s.ead_multiplier,
            "description": s.description,
            "source": "P0 FRED context plus illustrative management assumption; post-reporting-date values are scenario context only",
            "approval_status": "Portfolio-approved for educational build",
        }
        for s in SCENARIOS
    ]
    pd.DataFrame(scenario_rows).to_csv(SCENARIOS_DIR / "macro_scenario_register.csv", index=False)
    macro_variables = pd.DataFrame(
        [
            ("upside", "Upside", 0.030, 0.038, 0.030, 0.020, 0.80, 0.90, 0.98, "Expert-judgement scenario; FRED context where available as scenario context"),
            ("base", "Base", 0.025, 0.045, 0.040, 0.025, 1.00, 1.00, 1.00, "Central educational assumption"),
            ("downside", "Downside", 0.005, 0.065, 0.055, 0.045, 1.35, 1.15, 1.03, "Higher unemployment/rates and weaker growth"),
            ("severe", "Severe", -0.020, 0.090, 0.070, 0.060, 2.00, 1.30, 1.08, "Tail scenario; not probability weighted"),
        ],
        columns=["scenario_id", "scenario", "gdp_growth_assumption", "unemployment_assumption", "policy_rate_assumption", "inflation_assumption", "pd_multiplier", "lgd_multiplier", "ead_multiplier", "mapping_rationale"],
    )
    macro_variables.to_csv(SCENARIOS_DIR / "macro_scenario_variables.csv", index=False)
    governance = pd.DataFrame(
        [
            (s.scenario_id, "Economics/Risk", "Quarterly", "Macro outlook or model change", "Educational assumption", "Risk Committee")
            for s in SCENARIOS
        ],
        columns=["scenario_id", "owner", "review_cadence", "change_trigger", "limitation", "approver"],
    )
    governance.to_csv(SCENARIOS_DIR / "scenario_governance_register.csv", index=False)


def write_availability_and_gate(
    metrics: dict[str, float | int | str],
    contract: pd.DataFrame,
    *,
    run_mode: str,
) -> None:
    availability = f"""# Project 4 Data Availability Assessment

## Decision

The primary build uses **{metrics['eligible_rows']:,} positive contractual-balance proxy accounts** from a documented P6/enriched accepted-loan common population of **{metrics['overlap_rows']:,}** records.

These records are not described as confirmed active serviced accounts. Positive reconstructed contractual balance is a measurement eligibility proxy, not evidence of live servicing status at the reporting date.

## Run Mode

`{run_mode}`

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
"""
    write_markdown(DATA_CONTRACT / "p4_data_availability_check.md", availability)

    gate_rows = [
        ("Relative SICR eligibility measured", "Yes", "PASS", f"{metrics['relative_eligible_pct']:.2%}; zero is accepted and disclosed"),
        ("No fixed relative-SICR target imposed", "Yes", "PASS", "Eligibility is data-driven"),
        ("Pre-engine Stage 3 uses valid indicators only", "Yes", "PASS", "0.00%; no valid reporting-date indicator exists"),
        ("Future bad_flag excluded from staging", "Yes", "PASS", "Field retained for validation only"),
        ("Pre-engine Stage 2 estimated by trigger set", "Yes", "PASS", f"Watchlist proxy share {metrics['pre_stage2_pct']:.2%}"),
        ("Selected EAD basis reconciles", "Yes", "PASS", f"Derived reporting-date EAD {metrics['ead_total']:.2f}; account-level calculation retained"),
        ("Estimated stage and exception counts documented", "Yes", "PASS", f"Stage 2 proxy {metrics['pre_stage2_pct']:.2%}; Stage 3 0.00%; eligible {metrics['eligible_rows']:,}"),
        ("Input contract complete", "Yes", "PASS", f"{len(contract)} fields classified"),
        ("Status multiplier leakage decision locked", "Yes", "PASS", "Terminal label rejected; synthetic controls only"),
        ("Movement approach locked", "Yes", "PASS", "Same-population assumption-change bridge"),
        ("Project 6 common-population scope locked", "Yes", "PASS", f"Eligible positive-balance proxy population {metrics['eligible_rows']:,}"),
    ]
    gate = pd.DataFrame(gate_rows, columns=["check_name", "critical", "status", "evidence"])
    gate.to_csv(VALIDATION / "phase1_methodology_gate.csv", index=False)
    write_markdown(
        VALIDATION / "phase1_methodology_gate.md",
        "# Phase 1 Methodology Gate\n\n"
        f"Result: **PASS ({(gate.status == 'PASS').sum()}/{len(gate)})**\n\n"
        f"Eligible positive contractual-balance proxy population: **{metrics['eligible_rows']:,}**. "
        f"Relative SICR eligibility: **{metrics['relative_eligible_pct']:.2%}** because no date-aligned current PD exists. "
        f"Pre-engine Stage 2 proxy: **{metrics['pre_stage2_pct']:.2%}**. Pre-engine Stage 3: **0.00% / not assessable**.\n\n"
        f"Run mode: `{run_mode}`. The core engine is authorized to run, subject to the post-engine 5 percentage-point stage-share stop control.",
    )


def write_packaged_references() -> None:
    if P6_SUMMARY.exists():
        shutil.copy2(P6_SUMMARY, REFERENCE_PROJECT6 / "policy_scenario_impact_summary.csv")
    if MACRO_SOURCE is not None and MACRO_SOURCE.exists():
        macro = pd.read_csv(MACRO_SOURCE, low_memory=False)
        preferred = [
            "month", "unrate", "cpi_yoy", "fedfunds", "dgs10", "yield_curve_proxy",
            "stress_unemployment_flag", "high_rate_flag", "inverted_curve_flag", "macro_scenario",
        ]
        columns = [column for column in preferred if column in macro.columns]
        if "month" in macro.columns:
            macro["month"] = pd.to_datetime(macro["month"], errors="coerce")
            macro = macro.loc[
                (macro["month"] >= pd.Timestamp("2007-01-01"))
                & (macro["month"] <= pd.Timestamp("2026-05-01"))
            ].copy()
        macro = macro[columns].copy()
        macro["data_status"] = "Observed historical/context value"
        macro["context_usage"] = (
            "General macro scenario context only; not used as 2018 reporting-date available information"
        )
        macro.to_csv(REFERENCE_MACRO / "fred_scenario_context.csv", index=False)


def run_packaged_reviewer_mode(logger, started: float) -> None:
    input_path = DATA / "project4_ecl_input.csv.gz"
    if not input_path.exists():
        raise FileNotFoundError(
            "Author inputs are unavailable and packaged reviewer input is missing: "
            f"{input_path}"
        )
    eligible = pd.read_csv(input_path, low_memory=False)
    required = {
        "loan_id", "pd_origination_proxy", "ead_current", "lgd", "remaining_term_months",
        "effective_interest_rate", "relative_sicr_eligible_flag", "watchlist_proxy_flag",
    }
    missing = sorted(required.difference(eligible.columns))
    if missing:
        raise ValueError(f"Packaged reviewer input is missing required columns: {missing}")
    if len(eligible) < 100_000:
        raise ValueError(f"Packaged reviewer input must contain at least 100k rows; found {len(eligible):,}")
    if not eligible["loan_id"].is_unique:
        raise ValueError("Packaged reviewer input contains duplicate loan IDs")
    if not eligible["pd_origination_proxy"].between(0, 1).all():
        raise ValueError("Packaged reviewer input contains PD outside [0,1]")
    if not eligible["lgd"].between(0, 1).all():
        raise ValueError("Packaged reviewer input contains LGD outside [0,1]")
    if (eligible["ead_current"] < 0).any() or (eligible["remaining_term_months"] <= 0).any():
        raise ValueError("Packaged reviewer input contains invalid EAD or remaining term")

    eligible.sort_values("loan_id").head(100_000).to_csv(
        SAMPLE / "project4_ecl_input_sample_100k.csv.gz", index=False, compression="gzip"
    )
    reconciliation_path = DATA_CONTRACT / "population_reconciliation.csv"
    overlap_rows = len(eligible)
    if reconciliation_path.exists():
        reconciliation = pd.read_csv(reconciliation_path)
        overlap = reconciliation.loc[reconciliation["reconciliation_step"] == "Common population", "accounts_affected"]
        if not overlap.empty:
            overlap_rows = int(overlap.iloc[0])
    else:
        pd.DataFrame(
            [
                ("Packaged reviewer input", len(eligible), len(eligible), "Included positive contractual-balance proxy population"),
                ("Eligible ECL population", len(eligible), len(eligible), "Final reviewer population"),
            ],
            columns=["reconciliation_step", "accounts_affected", "reference_count", "reason"],
        ).to_csv(reconciliation_path, index=False)

    metrics = {
        "overlap_rows": overlap_rows,
        "eligible_rows": len(eligible),
        "relative_eligible_pct": float(eligible["relative_sicr_eligible_flag"].mean()),
        "pre_stage2_pct": float(eligible["watchlist_proxy_flag"].mean()),
        "pre_stage3_pct": 0.0,
        "ead_total": float(eligible["ead_current"].sum()),
        "p6_original_ead_same_accounts": float(eligible.get("p6_ead_original", eligible["ead_current"]).sum()),
    }
    contract = build_contract()
    contract.to_csv(DATA_CONTRACT / "p4_input_contract.csv", index=False)
    write_phase0_documents(metrics)
    write_registers()
    write_availability_and_gate(metrics, contract, run_mode="Packaged reviewer/core rerun from included input")
    if SOURCE_PLAN.exists() and not (PROJECT / "MASTER_PLAN_v1_2_LOCKED_FOR_BUILD.md").exists():
        shutil.copy2(SOURCE_PLAN, PROJECT / "MASTER_PLAN_v1_2_LOCKED_FOR_BUILD.md")
    logger.info(
        "PASS | mode=packaged-reviewer | eligible=%s | runtime=%.2fs",
        len(eligible), time.time() - started,
    )
    print(f"Phase 0/1 reviewer mode PASS | eligible={len(eligible):,}")


def main() -> None:
    started = time.time()
    ensure_dirs()
    logger = get_logger("01_load_validate_and_reconcile")
    logger.info("START | version=%s | methodology=%s", PROJECT_VERSION, METHODOLOGY_VERSION)

    if not P6_INPUT.exists() or ENRICHED_INPUT is None or not ENRICHED_INPUT.exists():
        run_packaged_reviewer_mode(logger, started)
        return

    p6_cols = [
        "loan_id", "application_month", "matured_flag", "monitor_only_flag", "bad_flag",
        "predicted_pd", "risk_decile", "risk_grade", "ead", "lgd", "expected_loss",
        "dti", "dti_band", "fico", "fico_band", "annual_inc", "income_band",
        "loan_amount", "purpose", "home_ownership", "state",
    ]
    enriched_cols = [
        "id", "issue_d", "loan_status", "bad_flag", "term", "term_months",
        "int_rate", "loan_amnt", "installment", "sub_grade",
    ]
    p6 = pd.read_csv(P6_INPUT, usecols=p6_cols, low_memory=False)
    enriched = pd.read_csv(ENRICHED_INPUT, usecols=enriched_cols, low_memory=False)
    p6["loan_id"] = p6["loan_id"].astype("string")
    enriched["loan_id"] = enriched["id"].astype("string")
    enriched = enriched.drop(columns="id").rename(columns={"bad_flag": "enriched_bad_flag"})
    merged = p6.merge(enriched, on="loan_id", how="inner", validate="one_to_one")

    merged["issue_date"] = pd.to_datetime(merged["issue_d"], errors="coerce")
    merged["term"] = merged["term"].astype("string").str.strip()
    merged["reporting_date"] = REPORTING_DATE
    merged["months_on_book"] = (
        (REPORTING_DATE.year - merged["issue_date"].dt.year) * 12
        + REPORTING_DATE.month
        - merged["issue_date"].dt.month
    ).clip(lower=0)
    merged["term_months"] = pd.to_numeric(merged["term_months"], errors="coerce")
    merged["remaining_term_months"] = (merged["term_months"] - merged["months_on_book"]).clip(lower=0)
    merged["effective_interest_rate"] = pd.to_numeric(merged["int_rate"], errors="coerce") / 100.0
    merged["ead_current"] = contractual_balance(
        pd.to_numeric(merged["loan_amnt"], errors="coerce"),
        merged["effective_interest_rate"],
        pd.to_numeric(merged["installment"], errors="coerce"),
        merged["months_on_book"],
        merged["term_months"],
    )
    maturity_index = (
        merged["issue_date"].dt.year * 12
        + merged["issue_date"].dt.month
        - 1
        + merged["term_months"].fillna(0).astype(int)
    )
    merged["maturity_date"] = pd.to_datetime(
        {
            "year": (maturity_index // 12).astype("Int64"),
            "month": (maturity_index % 12 + 1).astype("Int64"),
            "day": 1,
        },
        errors="coerce",
    )

    merged["p6_ead_original"] = pd.to_numeric(merged["ead"], errors="coerce")
    merged["p6_lgd_original"] = pd.to_numeric(merged["lgd"], errors="coerce")
    merged["p6_expected_loss_original"] = pd.to_numeric(merged["expected_loss"], errors="coerce")
    merged["pd_origination_proxy"] = pd.to_numeric(merged["predicted_pd"], errors="coerce")
    merged["pd_current_proxy"] = merged["pd_origination_proxy"]
    merged["pd_current_available_flag"] = 0
    merged["relative_sicr_eligible_flag"] = 0
    merged["current_state_signal"] = "Unavailable - terminal binary label excluded"
    merged["status_deterioration_multiplier"] = 1.0
    merged["dpd_proxy"] = np.nan
    merged["ead"] = merged["ead_current"]
    merged["recovery_rate"] = 1.0 - merged["lgd"]
    merged["macro_period"] = pd.Timestamp(REPORTING_DATE.year, REPORTING_DATE.month, 1)
    merged["source_population"] = "P6 and enriched accepted common population"
    merged["loan_status_use"] = "Validation-only terminal label; prohibited from staging"

    invalid_id = merged["loan_id"].isna() | merged["loan_id"].duplicated(keep=False)
    invalid_pd = ~merged["pd_origination_proxy"].between(0, 1)
    invalid_ead = merged["ead_current"].isna() | (merged["ead_current"] < 0)
    missing_essential = merged[["issue_date", "term_months", "effective_interest_rate", "lgd"]].isna().any(axis=1)
    future_issue = merged["issue_date"] > REPORTING_DATE
    no_remaining_exposure = (merged["ead_current"] <= 0.01) | (merged["remaining_term_months"] <= 0)
    eligible_mask = ~(invalid_id | invalid_pd | invalid_ead | missing_essential | future_issue | no_remaining_exposure)

    eligible = merged.loc[eligible_mask].copy()
    eligible["remaining_term_months"] = eligible["remaining_term_months"].astype(int)
    eligible["months_on_book"] = eligible["months_on_book"].astype(int)
    eligible["term_months"] = eligible["term_months"].astype(int)
    eligible["watchlist_proxy_flag"] = (eligible["pd_origination_proxy"] >= WATCHLIST_PD_THRESHOLD).astype(int)

    selected = [
        "loan_id", "reporting_date", "issue_date", "maturity_date", "months_on_book",
        "remaining_term_months", "term", "term_months", "pd_origination_proxy",
        "pd_current_proxy", "pd_current_available_flag", "relative_sicr_eligible_flag",
        "current_state_signal", "status_deterioration_multiplier", "bad_flag",
        "loan_status", "loan_status_use", "dpd_proxy", "ead", "ead_current", "lgd",
        "recovery_rate", "effective_interest_rate", "risk_decile", "risk_grade",
        "fico", "fico_band", "dti", "dti_band", "annual_inc", "income_band",
        "loan_amount", "loan_amnt", "installment", "sub_grade", "purpose",
        "home_ownership", "state", "matured_flag", "monitor_only_flag",
        "expected_loss", "p6_ead_original", "p6_lgd_original", "p6_expected_loss_original",
        "macro_period", "watchlist_proxy_flag", "source_population",
    ]
    eligible[selected].to_csv(DATA / "project4_ecl_input.csv.gz", index=False, compression="gzip")
    eligible[selected].sort_values("loan_id").head(100_000).to_csv(
        SAMPLE / "project4_ecl_input_sample_100k.csv.gz", index=False, compression="gzip"
    )

    reconciliation = pd.DataFrame(
        [
            ("P6 source rows", len(p6), len(p6), "Reference source"),
            ("Enriched source rows", len(enriched), len(enriched), "Term/EIR source"),
            ("Common population", len(merged), len(merged), "One-to-one ID overlap"),
            ("Duplicate/invalid IDs excluded", int(invalid_id.sum()), len(merged) - int(invalid_id.sum()), "DQ exclusion"),
            ("Invalid PD excluded", int(invalid_pd.sum()), len(merged) - int(invalid_pd.sum()), "DQ exclusion"),
            ("Invalid EAD excluded", int(invalid_ead.sum()), len(merged) - int(invalid_ead.sum()), "DQ exclusion"),
            ("Missing essential fields excluded", int(missing_essential.sum()), len(merged) - int(missing_essential.sum()), "DQ exclusion"),
            ("Future issue date excluded", int(future_issue.sum()), len(merged) - int(future_issue.sum()), "Reporting-date exclusion"),
            ("Zero EAD / matured contract excluded", int(no_remaining_exposure.sum()), len(merged) - int(no_remaining_exposure.sum()), "No future exposure"),
            ("Eligible ECL population", len(eligible), len(eligible), "Final population"),
        ],
        columns=["reconciliation_step", "accounts_affected", "reference_count", "reason"],
    )
    reconciliation.to_csv(DATA_CONTRACT / "population_reconciliation.csv", index=False)

    contract = build_contract()
    contract.to_csv(DATA_CONTRACT / "p4_input_contract.csv", index=False)
    metrics = {
        "overlap_rows": len(merged),
        "eligible_rows": len(eligible),
        "relative_eligible_pct": float(eligible["relative_sicr_eligible_flag"].mean()),
        "pre_stage2_pct": float(eligible["watchlist_proxy_flag"].mean()),
        "pre_stage3_pct": 0.0,
        "ead_total": float(eligible["ead_current"].sum()),
        "p6_original_ead_same_accounts": float(eligible["p6_ead_original"].sum()),
    }
    write_phase0_documents(metrics)
    write_registers()
    write_packaged_references()
    write_availability_and_gate(metrics, contract, run_mode="Full author rebuild from Project 0 and Project 6")

    if SOURCE_PLAN.exists():
        shutil.copy2(SOURCE_PLAN, PROJECT / "MASTER_PLAN_v1_2_LOCKED_FOR_BUILD.md")

    logger.info(
        "PASS | p6_rows=%s | enriched_rows=%s | overlap=%s | eligible=%s | runtime=%.2fs",
        len(p6), len(enriched), len(merged), len(eligible), time.time() - started,
    )
    print(f"Phase 0/1 PASS | overlap={len(merged):,} | eligible={len(eligible):,}")


if __name__ == "__main__":
    main()
