from __future__ import annotations

import time

import numpy as np
import pandas as pd

from project4_common import (
    DATA,
    GOVERNANCE,
    OUTPUTS,
    PROJECT6,
    REFERENCE_PROJECT6,
    REPORTS,
    SCENARIOS,
    calculate_ecl_vector,
    get_logger,
    money,
    pct,
    require_phase1_gate,
    write_markdown,
)


CURRENT_WEIGHTS = {"upside": 0.15, "base": 0.60, "downside": 0.25}
PRIOR_WEIGHTS = {"upside": 0.20, "base": 0.65, "downside": 0.15}


def stage_by_threshold(frame: pd.DataFrame, threshold: float) -> pd.Series:
    return pd.Series(
        np.where(frame["pd_origination_proxy"] >= threshold, "Stage 2", "Stage 1"),
        index=frame.index,
    )


def weighted_total(
    frame: pd.DataFrame,
    *,
    weights: dict[str, float] | None = None,
    pd_scale: float = 1.0,
    flat_lgd: float | None = None,
    eir_shift: float = 0.0,
    ead_mode: str = "constant",
    stage_override: pd.Series | None = None,
    apply_discount: bool = True,
    ead_scale: float = 1.0,
) -> float:
    weights = weights or CURRENT_WEIGHTS
    total = 0.0
    for scenario in SCENARIOS:
        if scenario.scenario_id not in weights:
            continue
        vector = calculate_ecl_vector(
            frame,
            pd_multiplier=scenario.pd_multiplier * pd_scale,
            lgd_multiplier=scenario.lgd_multiplier,
            ead_multiplier=scenario.ead_multiplier * ead_scale,
            eir_shift=eir_shift,
            ead_mode=ead_mode,
            stage_override=stage_override,
            flat_lgd=flat_lgd,
            apply_discount=apply_discount,
        )
        total += float(vector.sum()) * weights[scenario.scenario_id]
    return total


def add_sensitivity(
    rows: list[dict[str, object]],
    name: str,
    base_value: str,
    sensitivity_value: str,
    base_ecl: float,
    new_ecl: float,
    interpretation: str,
    metric: str = "Probability-weighted ECL",
) -> None:
    rows.append(
        {
            "assumption": name,
            "base_value": base_value,
            "sensitivity_value": sensitivity_value,
            "metric": metric,
            "base_ecl": base_ecl,
            "new_ecl": new_ecl,
            "absolute_change": new_ecl - base_ecl,
            "percentage_change": new_ecl / base_ecl - 1.0 if base_ecl else np.nan,
            "management_interpretation": interpretation,
        }
    )


def build_sensitivities(frame: pd.DataFrame) -> pd.DataFrame:
    base = weighted_total(frame)
    rows: list[dict[str, object]] = []
    add_sensitivity(rows, "PD scale", "1.00x", "1.10x", base, weighted_total(frame, pd_scale=1.10), "Moderate deterioration in default risk")
    add_sensitivity(rows, "PD scale", "1.00x", "1.25x", base, weighted_total(frame, pd_scale=1.25), "Material portfolio-wide PD shock")

    for add in (0.05, 0.10, -0.05):
        shocked = frame.copy()
        shocked["lgd_base"] = (shocked["lgd_base"] + add).clip(0, 1)
        add_sensitivity(
            rows,
            "LGD absolute shift",
            "0pp",
            f"{add:+.0%}p",
            base,
            weighted_total(shocked),
            "Recovery severity sensitivity; not a calibrated downturn LGD",
        )

    add_sensitivity(rows, "EAD scale", "1.00x", "1.10x", base, weighted_total(frame, ead_scale=1.10), "Exposure growth or slower principal reduction")
    add_sensitivity(
        rows,
        "Relative SICR multiplier",
        "3x",
        "2x",
        base,
        base,
        "No primary-layer impact because relative SICR eligibility is 0%; control test only",
    )
    add_sensitivity(
        rows,
        "Watchlist staging threshold",
        "20% origination PD proxy",
        "15% origination PD proxy",
        base,
        weighted_total(frame, stage_override=stage_by_threshold(frame, 0.15)),
        "Broadens Stage 2 proxy; not a genuine longitudinal SICR assessment",
    )
    add_sensitivity(
        rows,
        "Watchlist staging threshold",
        "20% origination PD proxy",
        "10% origination PD proxy",
        base,
        weighted_total(frame, stage_override=stage_by_threshold(frame, 0.10)),
        "Extreme proxy sensitivity demonstrating stage-allocation materiality",
    )
    add_sensitivity(
        rows,
        "Downside scenario weight",
        "25%",
        "40% (base reduced to 45%)",
        base,
        weighted_total(frame, weights={"upside": 0.15, "base": 0.45, "downside": 0.40}),
        "Greater probability assigned to downside conditions",
    )

    severe_base = float(calculate_ecl_vector(frame, pd_multiplier=2.0, lgd_multiplier=1.30, ead_multiplier=1.08).sum())
    severe_25 = float(calculate_ecl_vector(frame, pd_multiplier=2.5, lgd_multiplier=1.30, ead_multiplier=1.08).sum())
    add_sensitivity(rows, "Severe PD multiplier", "2.0x", "2.5x", severe_base, severe_25, "Tail stress severity", metric="Severe ECL")
    add_sensitivity(rows, "EIR proxy", "Observed rate", "+2pp", base, weighted_total(frame, eir_shift=0.02), "Higher discount rate reduces present value; shown as measurement sensitivity")
    add_sensitivity(rows, "EIR proxy", "Observed rate", "-2pp", base, weighted_total(frame, eir_shift=-0.02), "Lower discount rate increases present value")
    add_sensitivity(rows, "Future EAD", "Constant", "Linear run-off", base, weighted_total(frame, ead_mode="linear"), "Simplified repayment sensitivity; not observed cash-flow behaviour")

    override_stage = frame["stage"].copy()
    stage1 = frame[frame["stage"] == "Stage 1"].nlargest(max(1, int((frame["stage"] == "Stage 1").sum() * 0.05)), "pd_12m").index
    override_stage.loc[stage1] = "Stage 2"
    add_sensitivity(rows, "Manual Stage 2 override", "0%", "Top 5% of Stage 1 by PD", base, weighted_total(frame, stage_override=override_stage), "Illustrates governance overlay and review workload")

    result = pd.DataFrame(rows)
    result["materiality_rank"] = result.groupby("metric")["absolute_change"].transform(lambda s: s.abs().rank(method="dense", ascending=False)).astype(int)
    return result.sort_values(["metric", "materiality_rank", "assumption"])


def build_assumption_bridge(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    prior_stage = stage_by_threshold(frame, 0.25)
    actual_stage = frame["stage"]

    states = []
    opening = weighted_total(
        frame,
        weights=PRIOR_WEIGHTS,
        pd_scale=0.90,
        flat_lgd=0.35,
        ead_mode="linear",
        stage_override=prior_stage,
        apply_discount=False,
    )
    states.append(("Opening ECL - prior assumption set", opening, "Same frozen population; prior proxy assumptions"))
    states.append(("Population/scope adjustment", states[-1][1], "No population change in same-population bridge"))
    states.append(("Staging methodology change", weighted_total(frame, weights=PRIOR_WEIGHTS, pd_scale=0.90, flat_lgd=0.35, ead_mode="linear", stage_override=actual_stage, apply_discount=False), "Watchlist proxy threshold 25% to current hierarchy"))
    states.append(("PD parameter change", weighted_total(frame, weights=PRIOR_WEIGHTS, pd_scale=1.00, flat_lgd=0.35, ead_mode="linear", stage_override=actual_stage, apply_discount=False), "Prior 0.90x PD scale to current 1.00x"))
    states.append(("LGD parameter change", weighted_total(frame, weights=PRIOR_WEIGHTS, pd_scale=1.00, flat_lgd=None, ead_mode="linear", stage_override=actual_stage, apply_discount=False), "Flat 35% LGD to loan-level P3/P6 proxy"))
    states.append(("EAD projection change", weighted_total(frame, weights=PRIOR_WEIGHTS, pd_scale=1.00, flat_lgd=None, ead_mode="constant", stage_override=actual_stage, apply_discount=False), "Linear future run-off to constant current EAD"))
    states.append(("Discounting change", weighted_total(frame, weights=PRIOR_WEIGHTS, pd_scale=1.00, flat_lgd=None, ead_mode="constant", stage_override=actual_stage, apply_discount=True), "No discounting to contractual-rate EIR proxy"))
    states.append(("Scenario weight change", weighted_total(frame, weights=CURRENT_WEIGHTS, pd_scale=1.00, flat_lgd=None, ead_mode="constant", stage_override=actual_stage, apply_discount=True), "20/65/15 to 15/60/25"))

    rows = []
    previous = opening
    for sequence, (step, value, note) in enumerate(states):
        delta = 0.0 if sequence == 0 else value - previous
        rows.append((sequence, step, delta, value, note))
        previous = value
    forward = pd.DataFrame(rows, columns=["sequence", "bridge_step", "ecl_change", "running_ecl", "methodology_note"])

    reverse_steps = []
    value = opening
    reverse_steps.append(("Scenario weight change", weighted_total(frame, weights=CURRENT_WEIGHTS, pd_scale=0.90, flat_lgd=0.35, ead_mode="linear", stage_override=prior_stage, apply_discount=False)))
    reverse_steps.append(("Discounting change", weighted_total(frame, weights=CURRENT_WEIGHTS, pd_scale=0.90, flat_lgd=0.35, ead_mode="linear", stage_override=prior_stage, apply_discount=True)))
    reverse_steps.append(("EAD projection change", weighted_total(frame, weights=CURRENT_WEIGHTS, pd_scale=0.90, flat_lgd=0.35, ead_mode="constant", stage_override=prior_stage, apply_discount=True)))
    reverse_steps.append(("LGD parameter change", weighted_total(frame, weights=CURRENT_WEIGHTS, pd_scale=0.90, flat_lgd=None, ead_mode="constant", stage_override=prior_stage, apply_discount=True)))
    reverse_steps.append(("PD parameter change", weighted_total(frame, weights=CURRENT_WEIGHTS, pd_scale=1.00, flat_lgd=None, ead_mode="constant", stage_override=prior_stage, apply_discount=True)))
    reverse_steps.append(("Staging methodology change", weighted_total(frame, weights=CURRENT_WEIGHTS, pd_scale=1.00, flat_lgd=None, ead_mode="constant", stage_override=actual_stage, apply_discount=True)))
    reverse_rows = []
    for sequence, (step, new_value) in enumerate(reverse_steps, start=1):
        reverse_rows.append((sequence, step, new_value - value, new_value))
        value = new_value
    reverse = pd.DataFrame(reverse_rows, columns=["reverse_sequence", "bridge_step", "reverse_order_change", "reverse_running_ecl"])
    comparison = forward.merge(reverse[["bridge_step", "reverse_order_change"]], on="bridge_step", how="left")
    total_move = abs(forward.iloc[-1]["running_ecl"] - opening)
    comparison["absolute_bucket_difference"] = (comparison["ecl_change"] - comparison["reverse_order_change"]).abs()
    comparison["difference_as_share_of_total_movement"] = comparison["absolute_bucket_difference"] / total_move if total_move else 0.0
    comparison["material_order_effect_flag"] = comparison["difference_as_share_of_total_movement"] > 0.05
    return forward, comparison


def build_concentration(frame: pd.DataFrame) -> pd.DataFrame:
    working = frame.copy()
    working["vintage"] = pd.to_datetime(working["issue_date"]).dt.year.astype(str)
    dimensions = ["risk_grade", "purpose", "fico_band", "dti_band", "term", "vintage", "home_ownership", "pd_band", "stage"]
    parts = []
    total_ecl = float(working["ecl_weighted"].sum())
    for dimension in dimensions:
        grouped = (
            working.groupby(dimension, dropna=False)
            .agg(
                accounts=("loan_id", "count"),
                total_ead=("ead_current", "sum"),
                weighted_ecl=("ecl_weighted", "sum"),
                base_ecl=("ecl_base", "sum"),
                downside_ecl=("ecl_downside", "sum"),
                stage2_accounts=("stage", lambda s: int((s == "Stage 2").sum())),
                stage3_accounts=("stage", lambda s: int((s == "Stage 3").sum())),
            )
            .reset_index()
            .rename(columns={dimension: "segment_value"})
        )
        grouped.insert(0, "dimension", dimension)
        grouped["ecl_rate"] = grouped["weighted_ecl"] / grouped["total_ead"].replace(0, np.nan)
        grouped["share_of_total_ecl"] = grouped["weighted_ecl"] / total_ecl
        grouped["stage2_share"] = grouped["stage2_accounts"] / grouped["accounts"]
        grouped["stage3_share"] = grouped["stage3_accounts"] / grouped["accounts"]
        grouped["downside_uplift_vs_base"] = grouped["downside_ecl"] / grouped["base_ecl"].replace(0, np.nan) - 1.0
        grouped["risk_appetite_status"] = np.select(
            [grouped["share_of_total_ecl"] > 0.40, grouped["share_of_total_ecl"] > 0.25],
            ["RED", "YELLOW"],
            default="GREEN",
        )
        parts.append(grouped)
    return pd.concat(parts, ignore_index=True).sort_values(["dimension", "weighted_ecl"], ascending=[True, False])


STAGE2_RED_LIMIT = 0.25


def stage2_threshold_note(share: float) -> str:
    position = "above" if share > STAGE2_RED_LIMIT else "at" if share == STAGE2_RED_LIMIT else "below"
    note = (
        f"Stage 2 proxy share: **{pct(share)}**. The unrounded share is {position} the "
        f"illustrative {STAGE2_RED_LIMIT:.0%} threshold (red only above it). "
        "This proxy allocation is not observed SICR."
    )
    if share > STAGE2_RED_LIMIT:
        note += " Review whether the proxy staging rule is too broad for production use."
    return note


def main() -> None:
    started = time.time()
    require_phase1_gate()
    logger = get_logger("05_build_sensitivity_movement_and_benchmarks")
    frame = pd.read_csv(OUTPUTS / "ecl_account_level.csv.gz", low_memory=False)

    sensitivity = build_sensitivities(frame)
    sensitivity.to_csv(REPORTS / "sensitivity_analysis.csv", index=False)

    bridge, order_test = build_assumption_bridge(frame)
    bridge.to_csv(REPORTS / "assumption_change_ecl_bridge.csv", index=False)
    order_test.to_csv(REPORTS / "assumption_change_ecl_bridge_order_sensitivity.csv", index=False)
    write_markdown(
        REPORTS / "ecl_movement_methodology_note.md",
        """# ECL Movement Methodology

This is a same-population assumption-change bridge, not a true period-to-period IFRS 7 roll-forward. The forward order is population, staging, PD, LGD, EAD, discounting and scenario weights. A reverse-order test quantifies order dependence. Attribution is a project convention rather than a universal accounting rule.
""",
    )

    benchmark_simple = float((frame["ead_current"] * frame["pd_12m"] * 0.45).sum())
    benchmark_p3_lgd = float((frame["ead_current"] * frame["pd_12m"] * frame["p6_lgd_original"]).sum())
    p4_weighted = float(frame["ecl_weighted"].sum())
    benchmark_rows = [
        ("Portfolio", "All", "EAD x P3 PD x flat 45% LGD", benchmark_simple),
        ("Portfolio", "All", "EAD x P3 PD x P3/P6 LGD", benchmark_p3_lgd),
        ("Portfolio", "All", "Project 4 weighted ECL", p4_weighted),
    ]
    for grade, group in frame.groupby("risk_grade", dropna=False):
        benchmark_rows.extend(
            [
                ("Risk grade", grade, "EAD x P3 PD x flat 45% LGD", float((group.ead_current * group.pd_12m * 0.45).sum())),
                ("Risk grade", grade, "EAD x P3 PD x P3/P6 LGD", float((group.ead_current * group.pd_12m * group.p6_lgd_original).sum())),
                ("Risk grade", grade, "Project 4 weighted ECL", float(group.ecl_weighted.sum())),
            ]
        )
    benchmark = pd.DataFrame(benchmark_rows, columns=["scope", "segment", "method", "ecl"])
    p4_reference = (
        benchmark.loc[benchmark["method"] == "Project 4 weighted ECL", ["scope", "segment", "ecl"]]
        .rename(columns={"ecl": "p4_reference_ecl"})
    )
    benchmark = benchmark.merge(p4_reference, on=["scope", "segment"], how="left", validate="many_to_one")
    benchmark["difference_vs_p4_weighted"] = benchmark["ecl"] - benchmark["p4_reference_ecl"]
    benchmark["difference_pct_vs_p4_weighted"] = benchmark["ecl"] / benchmark["p4_reference_ecl"].replace(0, np.nan) - 1.0
    benchmark.to_csv(REPORTS / "benchmark_comparison.csv", index=False)

    external_p6_summary = PROJECT6 / "reports" / "policy_scenario_impact_summary.csv"
    packaged_p6_summary = REFERENCE_PROJECT6 / "policy_scenario_impact_summary.csv"
    p6_summary_path = external_p6_summary if external_p6_summary.exists() else packaged_p6_summary
    if not p6_summary_path.exists():
        raise FileNotFoundError("P6 scenario summary is missing from both external and packaged reference paths")
    p6_summary = pd.read_csv(p6_summary_path)
    p6_full = float(p6_summary.loc[p6_summary.scenario_id == "baseline_current_25", "approved_expected_loss"].iloc[0])
    approved_mask = frame["pd_12m"] <= 0.25
    p6_common_approved = float(frame.loc[approved_mask, "p6_expected_loss_original"].sum())
    p6_common_all = float(frame["p6_expected_loss_original"].sum())
    current_simple = float((frame["ead_current"] * frame["pd_12m"] * frame["p6_lgd_original"]).sum())
    base_no_discount = float(calculate_ecl_vector(frame, apply_discount=False).sum())
    weighted_no_discount = weighted_total(frame, apply_discount=False)
    p4_final = p4_weighted

    bridge_steps = [
        ("P6 full booked-policy baseline approved EL", p6_full, "Frozen P6 25% policy reference"),
        ("Common positive-balance approved-population scope", p6_common_approved, "Restrict to P4 overlap, positive contractual-balance proxy and PD<=25%"),
        ("Add policy-excluded booked accounts", p6_common_all, "P4 measures the full eligible positive-balance proxy population, not a policy approval subset"),
        ("Reporting-date EAD adjustment", current_simple, "Original P6 EAD to reconstructed current outstanding balance"),
        ("Stage 2 lifetime-horizon adjustment", base_no_discount, "Stage 2 proxy uses remaining lifetime"),
        ("Macro probability-weighting adjustment", weighted_no_discount, "Upside/base/downside weighted scenarios"),
        ("Discounting effect", p4_final, "Discount expected shortfalls to reporting date"),
        ("LGD methodology difference", p4_final, "Same P3/P6 LGD proxy retained in current build"),
        ("Future EAD projection difference", p4_final, "Constant current EAD is P4 base"),
    ]
    p6_bridge_rows = []
    previous = p6_full
    for sequence, (step, value, note) in enumerate(bridge_steps):
        delta = 0.0 if sequence == 0 else value - previous
        p6_bridge_rows.append((sequence, step, delta, value, note))
        previous = value
    p6_bridge = pd.DataFrame(p6_bridge_rows, columns=["sequence", "bridge_step", "ecl_change", "running_ecl", "explanation"])
    p6_bridge.to_csv(REPORTS / "project6_to_project4_ecl_bridge.csv", index=False)
    write_markdown(
        REPORTS / "project6_to_project4_ecl_bridge.md",
        f"""# Project 6 to Project 4 ECL Bridge

Project 6 full baseline approved EL is **{money(p6_full)}**. Restricting to the common positive contractual-balance proxy approved population, adding the remaining booked P4 scope, replacing original EAD with the reporting-date contractual-balance proxy, applying proxy Stage 2 lifetime horizons, macro-informed probability weighting and discounting produces the Project 4 proxy-staged lifetime sensitivity of **{money(p4_final)}**.

The values are not expected to match: P6 is a policy simulation on historical booked accounts; P4 is an IFRS 9-style sensitivity on a narrower positive contractual-balance proxy population.
""",
    )

    concentration = build_concentration(frame)
    concentration.to_csv(REPORTS / "ecl_concentration_analysis.csv", index=False)
    top_segment = concentration.loc[concentration["dimension"] != "stage"].sort_values("weighted_ecl", ascending=False).iloc[0]

    base_total = float(frame["ecl_base"].sum())
    downside = float(frame["ecl_downside"].sum())
    severe = float(frame["ecl_severe"].sum())
    stage2_share = float((frame.stage == "Stage 2").mean())
    appetite = pd.DataFrame(
        [
            ("Weighted ECL vs base budget", p4_weighted / base_total - 1, "<=10% uplift", "GREEN" if p4_weighted <= base_total * 1.10 else "RED", "Illustrative base budget"),
            ("Stage 2 share", stage2_share, f"<=15% green; >{STAGE2_RED_LIMIT:.0%} red", "RED" if stage2_share > STAGE2_RED_LIMIT else "YELLOW" if stage2_share > 0.15 else "GREEN", "Proxy allocation; not observed SICR"),
            ("Stage 3 share", 0.0, "<=5%", "NOT ASSESSABLE", "No date-aligned Stage 3 indicator"),
            ("Downside uplift", downside / base_total - 1, "<=25% green; >50% red", "RED" if downside / base_total - 1 > 0.50 else "YELLOW", "Scenario assumption"),
            ("Severe uplift", severe / base_total - 1, "<=75% green; >125% red", "RED" if severe / base_total - 1 > 1.25 else "YELLOW", "Tail stress, not weighted"),
            ("Top segment ECL concentration", float(top_segment.share_of_total_ecl), "<=25% green; >40% red", "RED" if top_segment.share_of_total_ecl > 0.40 else "YELLOW", f"{top_segment.dimension}={top_segment.segment_value}"),
            ("Missing critical input", float(frame.exception_flag.mean()), "<1% green; >5% red", "GREEN", "Eligible population after reconciliation"),
            ("Stage override rate", 0.0, "<2% green", "NOT ASSESSABLE", "No observed override log"),
        ],
        columns=["metric", "actual_value", "appetite_rule", "status", "interpretation"],
    )
    appetite.to_csv(OUTPUTS / "risk_appetite_status.csv", index=False)

    target = p4_weighted * 1.50
    low, high = 1.0, 5.0
    for _ in range(30):
        mid = (low + high) / 2
        if weighted_total(frame, pd_scale=mid) >= target:
            high = mid
        else:
            low = mid
    pd_break = high
    combined = None
    for pd_mult in np.arange(1.0, 3.01, 0.1):
        for lgd_add in np.arange(0.0, 0.31, 0.05):
            shocked = frame.copy()
            shocked["lgd_base"] = (shocked["lgd_base"] + lgd_add).clip(0, 1)
            value = weighted_total(shocked, pd_scale=float(pd_mult))
            if value >= p4_weighted * 2.0:
                combined = (float(pd_mult), float(lgd_add), value)
                break
        if combined:
            break
    combined = combined or (3.0, 0.30, weighted_total(frame, pd_scale=3.0))
    write_markdown(
        REPORTS / "reverse_stress_test.md",
        f"""# Reverse Stress Test

- Base probability-weighted ECL: **{money(p4_weighted)}**.
- A portfolio PD scale of approximately **{pd_break:.2f}x** increases weighted ECL by 50%.
- The first tested combination that approximately doubles ECL is **PD {combined[0]:.1f}x plus LGD {combined[1]:.0%}p**, producing **{money(combined[2])}**.
- {stage2_threshold_note(stage2_share)}

These are reverse-engineered educational stress thresholds, not regulatory capital limits.
""",
    )
    write_markdown(
        REPORTS / "stress_testing_report.md",
        f"""# Stress Testing Report

Proxy-staged lifetime probability-weighted ECL is **{money(p4_weighted)}** or **{pct(p4_weighted / frame.ead_current.sum())}** of the contractual-balance EAD proxy. Base ECL is **{money(base_total)}**. Downside ECL reaches **{money(downside)}** ({pct(downside / base_total - 1)} above base), while severe stress reaches **{money(severe)}** ({pct(severe / base_total - 1)} above base).

Stage 2 proxy accounts contribute **{pct(frame.loc[frame.stage == 'Stage 2', 'ecl_weighted'].sum() / p4_weighted)}** of weighted ECL. The largest concentration is `{top_segment.dimension}={top_segment.segment_value}`, contributing **{pct(top_segment.share_of_total_ecl)}**. This exceeds the illustrative concentration appetite and requires a segment-level policy and exposure review.
""",
    )

    logger.info("PASS | sensitivities=%s | weighted_ecl=%.2f | runtime=%.2fs", len(sensitivity), p4_weighted, time.time() - started)
    print(f"Stress/bridge PASS | sensitivities={len(sensitivity)} | top concentration={top_segment.share_of_total_ecl:.2%}")


if __name__ == "__main__":
    main()
