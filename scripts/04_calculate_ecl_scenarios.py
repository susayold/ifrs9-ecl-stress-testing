from __future__ import annotations

import time

import numpy as np
import pandas as pd

from project4_common import (
    DATA,
    OUTPUTS,
    SCENARIOS,
    calculate_ecl_vector,
    get_logger,
    require_phase1_gate,
    weighted_ecl_from_columns,
)


def aggregate(frame: pd.DataFrame, dimensions: list[str]) -> pd.DataFrame:
    grouped = (
        frame.groupby(dimensions, dropna=False)
        .agg(
            accounts=("loan_id", "count"),
            ead=("ead_current", "sum"),
            ecl_upside=("ecl_upside", "sum"),
            ecl_base=("ecl_base", "sum"),
            ecl_downside=("ecl_downside", "sum"),
            ecl_weighted=("ecl_weighted", "sum"),
            ecl_severe=("ecl_severe", "sum"),
            avg_pd_12m=("pd_12m", "mean"),
            avg_lgd=("lgd_base", "mean"),
            observed_bad_rate_validation_only=("bad_flag", "mean"),
        )
        .reset_index()
    )
    grouped["weighted_ecl_rate"] = grouped["ecl_weighted"] / grouped["ead"].replace(0, np.nan)
    return grouped


def main() -> None:
    started = time.time()
    require_phase1_gate()
    logger = get_logger("04_calculate_ecl_scenarios")
    frame = pd.read_csv(DATA / "risk_parameters.csv.gz", low_memory=False)

    for scenario in SCENARIOS:
        frame[f"ecl_{scenario.scenario_id}"] = calculate_ecl_vector(
            frame,
            pd_multiplier=scenario.pd_multiplier,
            lgd_multiplier=scenario.lgd_multiplier,
            ead_multiplier=scenario.ead_multiplier,
        )
    frame["ecl_weighted"] = weighted_ecl_from_columns(frame)

    # View A retains every eligible account in Stage 1 because the source cannot
    # support observed SICR or credit-impaired staging at the reporting date.
    data_supported_stage = pd.Series("Stage 1", index=frame.index, dtype="string")
    for scenario in SCENARIOS:
        frame[f"ecl_data_supported_12m_{scenario.scenario_id}"] = calculate_ecl_vector(
            frame,
            pd_multiplier=scenario.pd_multiplier,
            lgd_multiplier=scenario.lgd_multiplier,
            ead_multiplier=scenario.ead_multiplier,
            stage_override=data_supported_stage,
        )
    frame["ecl_data_supported_12m_weighted"] = (
        frame["ecl_data_supported_12m_upside"] * 0.15
        + frame["ecl_data_supported_12m_base"] * 0.60
        + frame["ecl_data_supported_12m_downside"] * 0.25
    )
    frame["segment"] = frame["purpose"].fillna("Unknown")
    frame["pd_band"] = pd.cut(
        frame["pd_12m"],
        bins=[0, 0.10, 0.15, 0.20, 0.25, 1.0],
        labels=["<=10%", "10-15%", "15-20%", "20-25%", ">25%"],
        include_lowest=True,
    ).astype("string")

    account_cols = [
        "loan_id", "reporting_date", "issue_date", "stage", "stage_reason",
        "primary_stage_trigger", "relative_sicr_eligible_flag", "pd_origination_proxy",
        "pd_current_proxy", "pd_12m", "pd_lifetime", "lgd_base", "ead_current",
        "eir_proxy", "remaining_term_months", "ecl_upside", "ecl_base",
        "ecl_downside", "ecl_weighted", "ecl_severe",
        "ecl_data_supported_12m_upside", "ecl_data_supported_12m_base",
        "ecl_data_supported_12m_downside", "ecl_data_supported_12m_weighted",
        "ecl_data_supported_12m_severe", "risk_grade", "pd_band",
        "purpose", "fico_band", "dti_band", "term", "home_ownership", "state",
        "bad_flag", "exception_flag", "p6_ead_original", "p6_lgd_original",
        "p6_expected_loss_original",
    ]
    frame[account_cols].to_csv(OUTPUTS / "ecl_account_level.csv.gz", index=False, compression="gzip")

    stage_summary = aggregate(frame, ["stage"])
    all_stages = pd.DataFrame({"stage": ["Stage 1", "Stage 2", "Stage 3", "Exception"]})
    stage_summary = all_stages.merge(stage_summary, on="stage", how="left").fillna(0)
    stage_summary["account_share"] = stage_summary["accounts"] / len(frame)
    stage_summary["ecl_share"] = stage_summary["ecl_weighted"] / frame["ecl_weighted"].sum()
    stage_summary.to_csv(OUTPUTS / "ecl_by_stage.csv", index=False)

    by_grade = aggregate(frame, ["risk_grade"])
    by_grade["ecl_share"] = by_grade["ecl_weighted"] / frame["ecl_weighted"].sum()
    by_grade.to_csv(OUTPUTS / "ecl_by_grade.csv", index=False)

    by_segment = aggregate(frame, ["purpose"])
    by_segment["ecl_share"] = by_segment["ecl_weighted"] / frame["ecl_weighted"].sum()
    by_segment.sort_values("ecl_weighted", ascending=False).to_csv(OUTPUTS / "ecl_by_segment.csv", index=False)

    scenario_rows = []
    total_ead = float(frame["ead_current"].sum())
    base_total = float(frame["ecl_base"].sum())
    for scenario in SCENARIOS:
        total = float(frame[f"ecl_{scenario.scenario_id}"].sum())
        scenario_rows.append(
            {
                "scenario_id": scenario.scenario_id,
                "scenario": scenario.name,
                "weight": scenario.weight,
                "weighted_flag": scenario.weighted,
                "pd_multiplier": scenario.pd_multiplier,
                "lgd_multiplier": scenario.lgd_multiplier,
                "ead_multiplier": scenario.ead_multiplier,
                "total_ecl": total,
                "ecl_rate": total / total_ead,
                "uplift_vs_base": total / base_total - 1.0,
            }
        )
    weighted_total = float(frame["ecl_weighted"].sum())
    scenario_rows.append(
        {
            "scenario_id": "probability_weighted",
            "scenario": "Probability-weighted ECL",
            "weight": 1.0,
            "weighted_flag": True,
            "pd_multiplier": np.nan,
            "lgd_multiplier": np.nan,
            "ead_multiplier": np.nan,
            "total_ecl": weighted_total,
            "ecl_rate": weighted_total / total_ead,
            "uplift_vs_base": weighted_total / base_total - 1.0,
        }
    )
    scenario_summary = pd.DataFrame(scenario_rows)
    scenario_summary.to_csv(OUTPUTS / "scenario_ecl_summary.csv", index=False)

    data_supported_total = float(frame["ecl_data_supported_12m_weighted"].sum())
    ecl_views = pd.DataFrame(
        [
            {
                "view_id": "view_a_data_supported_12m",
                "view_name": "View A - Evidence-constrained proxy 12-month ECL",
                "population_accounts": len(frame),
                "stage_1_accounts": len(frame),
                "stage_2_accounts": 0,
                "stage_3_accounts": 0,
                "stage_2_3_assessment": "Not assessable from available reporting-date evidence",
                "total_ecl": data_supported_total,
                "ecl_rate": data_supported_total / total_ead,
                "difference_vs_view_a": 0.0,
                "difference_pct_vs_view_a": 0.0,
                "interpretation": "Evidence-constrained proxy view; all eligible accounts retain a 12-month horizon.",
            },
            {
                "view_id": "view_b_proxy_staged_lifetime",
                "view_name": "View B - Proxy-staged lifetime ECL sensitivity",
                "population_accounts": len(frame),
                "stage_1_accounts": int((frame["stage"] == "Stage 1").sum()),
                "stage_2_accounts": int((frame["stage"] == "Stage 2").sum()),
                "stage_3_accounts": int((frame["stage"] == "Stage 3").sum()),
                "stage_2_3_assessment": "Stage 2 uses disclosed PD/watchlist proxy; Stage 3 remains not assessable",
                "total_ecl": weighted_total,
                "ecl_rate": weighted_total / total_ead,
                "difference_vs_view_a": weighted_total - data_supported_total,
                "difference_pct_vs_view_a": weighted_total / data_supported_total - 1.0,
                "interpretation": "Management sensitivity showing the effect of proxy Stage 2 lifetime horizons; not an accounting allowance.",
            },
        ]
    )
    ecl_views.to_csv(OUTPUTS / "ecl_view_comparison.csv", index=False)

    top = frame.nlargest(1000, "ecl_weighted")[
        ["loan_id", "stage", "risk_grade", "purpose", "ead_current", "pd_12m", "lgd_base", "ecl_weighted"]
    ].copy()
    top["share_of_portfolio_ecl"] = top["ecl_weighted"] / weighted_total
    top.to_csv(OUTPUTS / "top_ecl_contributors.csv", index=False)

    exception = pd.DataFrame(
        [
            ("No exception", int((frame["exception_flag"] == 0).sum()), "Eligible population"),
            ("Critical data exception", int((frame["exception_flag"] == 1).sum()), "Excluded or routed for remediation"),
        ],
        columns=["exception_type", "accounts", "action"],
    )
    exception.to_csv(OUTPUTS / "exception_summary.csv", index=False)

    if not (scenario_summary.loc[scenario_summary.scenario_id == "upside", "total_ecl"].iloc[0]
            <= base_total
            <= scenario_summary.loc[scenario_summary.scenario_id == "downside", "total_ecl"].iloc[0]
            <= scenario_summary.loc[scenario_summary.scenario_id == "severe", "total_ecl"].iloc[0]):
        raise RuntimeError("Scenario ECL ordering failed")

    logger.info(
        "PASS | rows=%s | evidence_constrained_proxy_12m=%.2f | proxy_staged_lifetime=%.2f | runtime=%.2fs",
        len(frame), data_supported_total, weighted_total, time.time() - started,
    )
    print(
        f"Scenario ECL PASS | evidence-constrained proxy 12m={data_supported_total:,.2f} | "
        f"proxy-staged lifetime={weighted_total:,.2f}"
    )


if __name__ == "__main__":
    main()
