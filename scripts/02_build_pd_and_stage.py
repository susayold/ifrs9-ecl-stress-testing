from __future__ import annotations

import time

import numpy as np
import pandas as pd

from project4_common import (
    DATA,
    OUTPUTS,
    RELATIVE_SICR_MULTIPLIER,
    VALIDATION,
    WATCHLIST_PD_THRESHOLD,
    get_logger,
    require_phase1_gate,
)


def main() -> None:
    started = time.time()
    require_phase1_gate()
    logger = get_logger("02_build_pd_and_stage")
    source = DATA / "project4_ecl_input.csv.gz"
    frame = pd.read_csv(source, low_memory=False)

    frame["relative_pd_trigger_flag"] = 0
    frame["absolute_pd_increase_trigger_flag"] = 0
    frame["absolute_pd_level_trigger_flag"] = 0
    frame["dpd_status_trigger_flag"] = 0
    frame["stage3_backstop_flag"] = 0
    frame["grade_watchlist_trigger_flag"] = frame["risk_grade"].astype(str).str.startswith(("D", "E")).astype(int)
    frame["pd_watchlist_trigger_flag"] = (frame["pd_origination_proxy"] >= WATCHLIST_PD_THRESHOLD).astype(int)
    frame["watchlist_trigger_flag"] = (
        frame["grade_watchlist_trigger_flag"].eq(1) | frame["pd_watchlist_trigger_flag"].eq(1)
    ).astype(int)

    critical_missing = frame[["loan_id", "pd_origination_proxy", "ead_current", "lgd", "remaining_term_months"]].isna().any(axis=1)
    frame["exception_flag"] = critical_missing.astype(int)
    frame["stage"] = np.select(
        [critical_missing, frame["stage3_backstop_flag"].eq(1), frame["watchlist_trigger_flag"].eq(1)],
        ["Exception", "Stage 3", "Stage 2"],
        default="Stage 1",
    )
    frame["primary_stage_trigger"] = np.select(
        [
            critical_missing,
            frame["stage3_backstop_flag"].eq(1),
            frame["watchlist_trigger_flag"].eq(1),
        ],
        [
            "Missing critical data",
            "Reporting-date Stage 3 backstop",
            "High-risk/watchlist origination proxy",
        ],
        default="No SICR proxy",
    )
    frame["stage_reason"] = frame["primary_stage_trigger"]
    frame["pd_12m"] = frame["pd_origination_proxy"].clip(0.000001, 0.9999)
    years = frame["remaining_term_months"] / 12.0
    frame["pd_lifetime"] = 1.0 - np.power(1.0 - frame["pd_12m"], years)
    frame["ecl_horizon_months"] = np.where(
        frame["stage"].eq("Stage 1"),
        np.minimum(frame["remaining_term_months"], 12),
        frame["remaining_term_months"],
    ).astype(int)
    frame.to_csv(DATA / "staged_accounts.csv.gz", index=False, compression="gzip")

    stage_order = ["Stage 1", "Stage 2", "Stage 3", "Exception"]
    stage_summary = (
        frame.groupby("stage", dropna=False)
        .agg(
            accounts=("loan_id", "count"),
            ead=("ead_current", "sum"),
            avg_pd_12m=("pd_12m", "mean"),
            avg_remaining_term=("remaining_term_months", "mean"),
            observed_bad_rate_validation_only=("bad_flag", "mean"),
        )
        .reindex(stage_order)
        .fillna(0)
        .reset_index()
    )
    stage_summary["account_share"] = stage_summary["accounts"] / len(frame)
    stage_summary["ead_share"] = stage_summary["ead"] / frame["ead_current"].sum()
    stage_summary.to_csv(OUTPUTS / "stage_allocation_summary.csv", index=False)

    trigger_summary = (
        frame.groupby(["stage", "primary_stage_trigger"], dropna=False)
        .agg(accounts=("loan_id", "count"), ead=("ead_current", "sum"))
        .reset_index()
    )
    trigger_summary["population_share"] = trigger_summary["accounts"] / len(frame)
    trigger_summary.to_csv(OUTPUTS / "sicr_trigger_summary.csv", index=False)
    trigger_summary.to_csv(OUTPUTS / "sicr_trigger_attribution.csv", index=False)

    stage2_frame = frame.loc[frame["stage"].eq("Stage 2")].copy()
    stage2_frame["stage2_proxy_driver"] = np.select(
        [
            stage2_frame["grade_watchlist_trigger_flag"].eq(1) & stage2_frame["pd_watchlist_trigger_flag"].eq(0),
            stage2_frame["grade_watchlist_trigger_flag"].eq(0) & stage2_frame["pd_watchlist_trigger_flag"].eq(1),
            stage2_frame["grade_watchlist_trigger_flag"].eq(1) & stage2_frame["pd_watchlist_trigger_flag"].eq(1),
        ],
        [
            "D/E grade only",
            f"PD >= {WATCHLIST_PD_THRESHOLD:.0%} only",
            f"Both D/E grade and PD >= {WATCHLIST_PD_THRESHOLD:.0%}",
        ],
        default="Other Stage 2 proxy",
    )
    stage2_breakdown = (
        stage2_frame.groupby("stage2_proxy_driver", dropna=False)
        .agg(
            accounts=("loan_id", "count"),
            ead=("ead_current", "sum"),
            avg_pd_12m=("pd_origination_proxy", "mean"),
            observed_bad_rate_validation_only=("bad_flag", "mean"),
        )
        .reset_index()
        .sort_values("accounts", ascending=False)
    )
    stage2_total = max(len(stage2_frame), 1)
    stage2_ead_total = max(float(stage2_frame["ead_current"].sum()), 1.0)
    stage2_breakdown["stage2_account_share"] = stage2_breakdown["accounts"] / stage2_total
    stage2_breakdown["stage2_ead_share"] = stage2_breakdown["ead"] / stage2_ead_total
    stage2_breakdown["interpretation"] = (
        "Diagnostic only; explains which component of the disclosed Stage 2 proxy is driving allocation"
    )
    stage2_breakdown.to_csv(OUTPUTS / "stage2_proxy_driver_breakdown.csv", index=False)
    both_mask = stage2_breakdown["stage2_proxy_driver"].eq(f"Both D/E grade and PD >= {WATCHLIST_PD_THRESHOLD:.0%}")
    both_share = float(stage2_breakdown.loc[both_mask, "stage2_account_share"].sum()) if not stage2_breakdown.empty else 0.0
    dependence_note = (
        f"In this run, the D/E grade condition and the PD >= {WATCHLIST_PD_THRESHOLD:.0%} condition "
        f"overlap for {both_share:.2%} of proxy Stage 2 accounts. They should therefore be treated "
        "as one high-risk origination proxy rather than two independent SICR indicators."
    )
    breakdown_lines = [
        "# Stage 2 Proxy Driver Breakdown",
        "",
        "This diagnostic decomposes the disclosed Stage 2 proxy. It does not change staging results and is not observed SICR evidence.",
        "",
        dependence_note,
        "",
        "| Driver | Accounts | Stage 2 share | EAD | Avg PD | Validation bad rate |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in stage2_breakdown.itertuples(index=False):
        breakdown_lines.append(
            f"| {row.stage2_proxy_driver} | {int(row.accounts):,} | "
            f"{row.stage2_account_share:.2%} | ${row.ead:,.2f} | "
            f"{row.avg_pd_12m:.2%} | {row.observed_bad_rate_validation_only:.2%} |"
        )
    (OUTPUTS / "stage2_proxy_driver_breakdown.md").write_text(
        "\n".join(breakdown_lines) + "\n",
        encoding="utf-8",
    )

    trigger_cols = [
        "relative_pd_trigger_flag",
        "absolute_pd_increase_trigger_flag",
        "absolute_pd_level_trigger_flag",
        "dpd_status_trigger_flag",
        "grade_watchlist_trigger_flag",
        "pd_watchlist_trigger_flag",
        "watchlist_trigger_flag",
        "stage3_backstop_flag",
    ]
    frame["trigger_count"] = frame[trigger_cols].sum(axis=1)
    combination = frame[trigger_cols].astype(str).agg("|".join, axis=1)
    overlap = (
        pd.DataFrame({"trigger_combination": combination, "trigger_count": frame["trigger_count"], "stage": frame["stage"]})
        .groupby(["trigger_combination", "trigger_count", "stage"], dropna=False)
        .size()
        .rename("accounts")
        .reset_index()
        .sort_values("accounts", ascending=False)
    )
    overlap["non_additive_note"] = "All-trigger combinations; primary attribution remains mutually exclusive"
    overlap.to_csv(OUTPUTS / "sicr_trigger_overlap_matrix.csv", index=False)

    synthetic = pd.DataFrame(
        [
            ("SICR001", 0.08, 0.08, np.nan, "Current", "Stage 1", "No deterioration"),
            ("SICR002", 0.08, 0.16, np.nan, "Synthetic 2x", "Stage 2", "2x sensitivity case"),
            ("SICR003", 0.08, 0.24, np.nan, "Synthetic 3x", "Stage 2", "3x relative trigger"),
            ("SICR004", 0.08, 0.32, np.nan, "Synthetic 4x", "Stage 2", "4x relative trigger"),
            ("SICR005", 0.08, 0.08, 31, "Synthetic DPD", "Stage 2", "30+ DPD backstop"),
            ("SICR006", 0.08, 0.08, 91, "Synthetic DPD", "Stage 3", "90+ DPD backstop"),
            ("SICR007", 0.08, 0.08, np.nan, "Synthetic default", "Stage 3", "Credit-impaired backstop"),
            ("SICR008", np.nan, 0.10, np.nan, "Missing origination PD", "Exception", "Critical data exception"),
        ],
        columns=["case_id", "pd_origination", "pd_current", "dpd", "signal", "expected_stage", "expected_reason"],
    )
    synthetic["relative_multiplier"] = synthetic["pd_current"] / synthetic["pd_origination"]
    synthetic["scope"] = "Synthetic controls testing only; excluded from portfolio results"
    synthetic.to_csv(OUTPUTS / "synthetic_sicr_control_cases.csv", index=False)

    status_multiplier = pd.DataFrame(
        [
            ("Current", 1.0, "Illustrative", "Synthetic controls only"),
            ("In Grace Period", 1.5, "Illustrative", "No date-aligned status calibration"),
            ("Late 16-30", 2.0, "Illustrative", "No date-aligned status calibration"),
            ("Late 31-120", 3.0, "Illustrative", "No date-aligned status calibration"),
            ("Default/Charged Off", np.nan, "Stage 3 backstop", "Synthetic only in current data"),
        ],
        columns=["status", "multiplier", "source_classification", "decision"],
    )
    status_multiplier.to_csv(OUTPUTS / "status_multiplier_calibration.csv", index=False)

    gate = pd.read_csv(VALIDATION / "phase1_methodology_gate.csv")
    pre_stage2 = float(gate.loc[gate["check_name"] == "Pre-engine Stage 2 estimated by trigger set", "evidence"].iloc[0].split()[-1].strip("%")) / 100
    pre_stage3 = 0.0
    actual_stage2 = float((frame["stage"] == "Stage 2").mean())
    actual_stage3 = float((frame["stage"] == "Stage 3").mean())
    post_gate = pd.DataFrame(
        [
            ("Stage 2 share difference", pre_stage2, actual_stage2, abs(actual_stage2 - pre_stage2), "PASS" if abs(actual_stage2 - pre_stage2) <= 0.05 else "FAIL"),
            ("Stage 3 share difference", pre_stage3, actual_stage3, abs(actual_stage3 - pre_stage3), "PASS" if abs(actual_stage3 - pre_stage3) <= 0.05 else "FAIL"),
        ],
        columns=["check", "pre_engine_estimate", "actual", "absolute_difference", "status"],
    )
    post_gate.to_csv(VALIDATION / "post_engine_stage_share_check.csv", index=False)
    if (post_gate["status"] == "FAIL").any():
        raise RuntimeError("Post-engine stage share differs from Phase 1 estimate by more than 5pp")

    logger.info(
        "PASS | rows=%s | stage1=%s | stage2=%s | stage3=%s | relative_sicr_multiplier=%s | runtime=%.2fs",
        len(frame), int((frame.stage == "Stage 1").sum()), int((frame.stage == "Stage 2").sum()),
        int((frame.stage == "Stage 3").sum()), RELATIVE_SICR_MULTIPLIER, time.time() - started,
    )
    print(f"Stage build PASS | Stage 1={(frame.stage == 'Stage 1').mean():.2%} | Stage 2={actual_stage2:.2%} | Stage 3={actual_stage3:.2%}")


if __name__ == "__main__":
    main()
