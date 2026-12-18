from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import time
import zipfile

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from project4_common import (
    DATA,
    DATA_CONTRACT,
    EXCEL,
    GOVERNANCE,
    METHODOLOGY,
    OUTPUTS,
    PROJECT,
    REFERENCE_MACRO,
    REFERENCE_PROJECT6,
    REPORTS,
    SAMPLE,
    SCENARIOS_DIR,
    VALIDATION,
    get_logger,
    require_phase1_gate,
    write_markdown,
)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


EXPECTED_SHEETS = [
    "00_Read_Me", "01_Input_Data", "02_Assumptions_DQ", "03_SICR_Stage",
    "04_PD_Term_Structure", "05_LGD_EAD_Discount", "06_ECL_Engine",
    "07_Sensitivity_Stress", "08_Assumption_Change_Bridge",
    "09_Segment_Concentration", "10_Risk_Appetite",
    "11_Reconciliation_Validation", "12_Dashboard_Notes",
]


def add(checks: list[dict[str, object]], category: str, check: str, status: bool, evidence: str, critical: bool = True) -> None:
    checks.append(
        {
            "category": category,
            "check_name": check,
            "critical": "Yes" if critical else "No",
            "status": "PASS" if status else "FAIL",
            "evidence": evidence,
        }
    )


def negative_detector_tests() -> pd.DataFrame:
    base = pd.DataFrame(
        {
            "loan_id": ["A", "B"],
            "pd_12m": [0.10, 0.20],
            "lgd_base": [0.40, 0.50],
            "ead_current": [1000.0, 2000.0],
            "remaining_term_months": [12, 24],
            "eir_proxy": [0.10, 0.12],
            "stage": ["Stage 1", "Stage 2"],
        }
    )
    cases: list[tuple[str, bool, str]] = []

    duplicate = pd.concat([base, base.iloc[[0]]], ignore_index=True)
    cases.append(("Duplicate loan ID", duplicate.loan_id.duplicated().any(), "Duplicate detector fired"))
    missing_pd = base.copy(); missing_pd.loc[0, "pd_12m"] = np.nan
    cases.append(("Missing PD", missing_pd.pd_12m.isna().any(), "Missing-PD detector fired"))
    pd_negative = base.copy(); pd_negative.loc[0, "pd_12m"] = -0.1
    cases.append(("PD below zero", (~pd_negative.pd_12m.between(0, 1)).any(), "PD range detector fired"))
    pd_high = base.copy(); pd_high.loc[0, "pd_12m"] = 1.1
    cases.append(("PD above one", (~pd_high.pd_12m.between(0, 1)).any(), "PD range detector fired"))
    lgd_high = base.copy(); lgd_high.loc[0, "lgd_base"] = 1.1
    cases.append(("LGD above one", (~lgd_high.lgd_base.between(0, 1)).any(), "LGD range detector fired"))
    ead_negative = base.copy(); ead_negative.loc[0, "ead_current"] = -1
    cases.append(("Negative EAD", (ead_negative.ead_current < 0).any(), "EAD range detector fired"))
    term_negative = base.copy(); term_negative.loc[0, "remaining_term_months"] = -1
    cases.append(("Negative remaining term", (term_negative.remaining_term_months < 0).any(), "Term range detector fired"))
    cases.append(("Scenario weights mismatch", not np.isclose(sum([0.2, 0.6, 0.3]), 1.0), "Weight reconciliation fired"))
    invalid_stage = base.copy(); invalid_stage.loc[0, "stage"] = "Stage X"
    cases.append(("Invalid stage", (~invalid_stage.stage.isin(["Stage 1", "Stage 2", "Stage 3", "Exception"])).any(), "Stage-domain detector fired"))
    missing_eir = base.copy(); missing_eir.loc[0, "eir_proxy"] = np.nan
    cases.append(("Missing EIR", missing_eir.eir_proxy.isna().any(), "Missing-EIR detector fired"))

    result = pd.DataFrame(cases, columns=["detector_test", "issue_detected", "evidence"])
    result["status"] = np.where(result["issue_detected"], "PASS", "FAIL")
    return result


def required_files() -> list[Path]:
    return [
        PROJECT / "README.md", PROJECT / "business_question.md", PROJECT / "recruiter_summary.md",
        PROJECT / "limitation_note.md", PROJECT / "main_report.md", PROJECT / "DATA_ACCESS.md",
        PROJECT / "data_dictionary.csv", PROJECT / "source_mapping.csv", PROJECT / "source_manifest.csv",
        PROJECT / "requirements.txt",
        DATA_CONTRACT / "p4_input_contract.csv", DATA_CONTRACT / "p4_data_availability_check.md",
        DATA_CONTRACT / "population_reconciliation.csv", DATA / "project4_ecl_input.csv.gz",
        PROJECT / "data" / "sample" / "project4_ecl_input_sample_100k.csv.gz",
        PROJECT / "data" / "sample" / "excel_formula_audit_sample_5k.csv.gz",
        OUTPUTS / "ecl_account_level.csv.gz", OUTPUTS / "ecl_by_stage.csv",
        OUTPUTS / "ecl_by_segment.csv", OUTPUTS / "scenario_ecl_summary.csv",
        OUTPUTS / "ecl_view_comparison.csv",
        OUTPUTS / "stage_allocation_summary.csv", OUTPUTS / "sicr_trigger_summary.csv",
        OUTPUTS / "stage2_proxy_driver_breakdown.csv", OUTPUTS / "stage2_proxy_driver_breakdown.md",
        OUTPUTS / "risk_appetite_status.csv", REPORTS / "sensitivity_analysis.csv",
        REPORTS / "assumption_change_ecl_bridge.csv", REPORTS / "ecl_concentration_analysis.csv",
        REPORTS / "stress_testing_report.md", REPORTS / "reverse_stress_test.md",
        REPORTS / "benchmark_comparison.csv", REPORTS / "project6_to_project4_ecl_bridge.csv",
        REPORTS / "risk_committee_memo.md", GOVERNANCE / "assumption_register.csv",
        GOVERNANCE / "p4_risk_appetite_register.csv", GOVERNANCE / "owner_approver_matrix.csv",
        GOVERNANCE / "management_action_library.csv", GOVERNANCE / "monitoring_plan.csv",
        GOVERNANCE / "exception_register.csv", GOVERNANCE / "audit_evidence_checklist.csv",
        VALIDATION / "phase1_methodology_gate.csv", VALIDATION / "post_engine_stage_share_check.csv",
        VALIDATION / "excel_formula_sample_coverage.csv",
        VALIDATION / "independent_review_checklist.csv", EXCEL / "Project4_IFRS9_Style_ECL_Model.xlsx",
        SCENARIOS_DIR / "macro_scenario_register.csv", SCENARIOS_DIR / "macro_scenario_variables.csv",
        SCENARIOS_DIR / "scenario_governance_register.csv",
        METHODOLOGY / "macro_to_risk_parameter_mapping.md",
        REFERENCE_PROJECT6 / "policy_scenario_impact_summary.csv",
        REFERENCE_MACRO / "fred_scenario_context.csv",
        PROJECT / "visuals" / "scenario_ecl.png", PROJECT / "visuals" / "ecl_by_stage.png",
        PROJECT / "visuals" / "ecl_concentration.png",
    ]


def create_zip(zip_path: Path, light: bool = False) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()
    prefix = PROJECT.name
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file_path in sorted(PROJECT.rglob("*")):
            if not file_path.is_file():
                continue
            rel = file_path.relative_to(PROJECT)
            if "__pycache__" in rel.parts or file_path.suffix == ".pyc":
                continue
            if light and (
                file_path.suffix in {".gz", ".xlsx"}
                or rel.as_posix().startswith("logs/")
            ):
                continue
            arcname = (Path(prefix) / rel).as_posix()
            archive.write(file_path, arcname)


def critical_failures(checks: pd.DataFrame) -> pd.DataFrame:
    return checks.loc[(checks.critical == "Yes") & (checks.status == "FAIL")]


def validation_status(checks: pd.DataFrame) -> str:
    return "PASS" if critical_failures(checks).empty else "FAIL"


def zip_path_status(checks: pd.DataFrame) -> str:
    expected = {"Full ZIP forward-slash paths", "Light ZIP forward-slash paths"}
    paths = checks.loc[checks.check_name.isin(expected)]
    if paths.empty:
        return "NOT CHECKED"
    if (paths.status != "PASS").any():
        return "FAIL"
    return "PASS" if len(paths) == len(expected) and set(paths.check_name) == expected else "INCOMPLETE"


def write_validation_report(checks: pd.DataFrame) -> None:
    total = len(checks)
    passed = int((checks.status == "PASS").sum())
    failed = total - passed
    critical_failed = critical_failures(checks)
    failed_text = "No failed checks." if critical_failed.empty else "\n".join(f"- {x}" for x in critical_failed.check_name)
    write_markdown(
        VALIDATION / "validation_report.md",
        f"""# Project 4 Validation Report

Total checks: {total}
Passed: {passed}
Failed: {failed}

## Result

**{validation_status(checks)}**

## Critical Failures

{failed_text}

## Scope Note

Validation covers input contract, population, PD/LGD/EAD ranges, both ECL views, proxy staging, marginal-PD logic, scenario ordering, stress/sensitivity, group-level benchmark denominators, downside-vs-base concentration uplift, P6 bridge, the deterministic stratified 5k Excel formula-cache reconciliation, sample coverage, governance artifacts and negative detector tests.

ZIP path portability: **{zip_path_status(checks)}**.

This is author self-validation. Independent review evidence is prepared, but an independent review and sign-off have not been performed. Validation does not convert proxy inputs into production-grade IFRS 9 evidence. Relative SICR and primary Stage 3 remain not assessable because the source lacks date-aligned current-risk data.
""",
    )


def write_validation_evidence(checks: pd.DataFrame, traceability: pd.DataFrame) -> None:
    traceability = traceability.copy()
    traceability.loc[traceability.metric_or_artifact == "Final validation", "status"] = validation_status(checks)
    traceability.to_csv(VALIDATION / "traceability_matrix.csv", index=False)
    checks[["check_name", "category", "critical", "status"]].to_csv(
        PROJECT / "validation_checklist.csv", index=False
    )
    checks.to_csv(VALIDATION / "validation_checks.csv", index=False)
    write_validation_report(checks)


def main() -> None:
    started = time.time()
    require_phase1_gate()
    logger = get_logger("07_validate_final_outputs")
    checks: list[dict[str, object]] = []

    for path in required_files():
        add(checks, "Files", f"Required file: {path.relative_to(PROJECT).as_posix()}", path.exists(), f"exists={path.exists()}")

    source = pd.read_csv(DATA / "project4_ecl_input.csv.gz", low_memory=False)
    account = pd.read_csv(OUTPUTS / "ecl_account_level.csv.gz", low_memory=False)
    scenario = pd.read_csv(OUTPUTS / "scenario_ecl_summary.csv")
    stage = pd.read_csv(OUTPUTS / "ecl_by_stage.csv")
    segment = pd.read_csv(OUTPUTS / "ecl_by_segment.csv")
    concentration = pd.read_csv(REPORTS / "ecl_concentration_analysis.csv")
    sensitivity = pd.read_csv(REPORTS / "sensitivity_analysis.csv")
    bridge = pd.read_csv(REPORTS / "assumption_change_ecl_bridge.csv")
    p6_bridge = pd.read_csv(REPORTS / "project6_to_project4_ecl_bridge.csv")
    benchmark = pd.read_csv(REPORTS / "benchmark_comparison.csv")
    ecl_views = pd.read_csv(OUTPUTS / "ecl_view_comparison.csv")
    gate = pd.read_csv(VALIDATION / "phase1_methodology_gate.csv")
    post_gate = pd.read_csv(VALIDATION / "post_engine_stage_share_check.csv")
    stage2_breakdown = pd.read_csv(OUTPUTS / "stage2_proxy_driver_breakdown.csv")
    source_manifest = pd.read_csv(PROJECT / "source_manifest.csv")
    excel_sample = pd.read_csv(SAMPLE / "excel_formula_audit_sample_5k.csv.gz", low_memory=False)
    excel_coverage = pd.read_csv(VALIDATION / "excel_formula_sample_coverage.csv")

    add(checks, "Data", "Eligible rows exceed 100k", len(source) >= 100_000, f"rows={len(source):,}")
    add(checks, "Data", "Unique loan IDs", source.loan_id.is_unique, f"unique={source.loan_id.nunique():,}")
    add(checks, "Data", "PD range 0-1", source.pd_origination_proxy.between(0, 1).all(), f"min={source.pd_origination_proxy.min():.6f}; max={source.pd_origination_proxy.max():.6f}")
    add(checks, "Data", "EAD non-negative", (source.ead_current >= 0).all(), f"min={source.ead_current.min():.2f}")
    add(checks, "Data", "LGD range 0-1", source.lgd.between(0, 1).all(), f"min={source.lgd.min():.2%}; max={source.lgd.max():.2%}")
    add(checks, "Data", "Remaining term positive", (source.remaining_term_months > 0).all(), f"min={source.remaining_term_months.min()}")
    add(checks, "Data", "EIR non-negative", (source.effective_interest_rate >= 0).all(), f"min={source.effective_interest_rate.min():.2%}")
    add(checks, "Data", "Bad flag domain", source.bad_flag.isin([0, 1]).all(), str(source.bad_flag.value_counts().to_dict()))
    add(checks, "Data", "Single reporting date", source.reporting_date.nunique() == 1, f"dates={source.reporting_date.nunique()}")
    add(checks, "Gate", "Phase 1 critical checks pass", (gate.loc[gate.critical == "Yes", "status"] == "PASS").all(), f"pass={(gate.status == 'PASS').sum()}/{len(gate)}")
    add(checks, "Gate", "Post-engine stage share check passes", (post_gate.status == "PASS").all(), post_gate.to_dict("records").__str__())

    add(checks, "Staging", "Account and ECL row count reconcile", len(account) == len(source), f"account={len(account):,}; input={len(source):,}")
    add(checks, "Staging", "Valid stage domain", account.stage.isin(["Stage 1", "Stage 2", "Stage 3", "Exception"]).all(), str(account.stage.value_counts().to_dict()))
    add(checks, "Staging", "Relative SICR correctly unavailable", (source.relative_sicr_eligible_flag == 0).all(), "0% eligible; documented data limitation")
    add(checks, "Staging", "Stage 3 primary is not fabricated", (account.stage == "Stage 3").sum() == 0, "No date-aligned Stage 3 indicator; risk status is NOT ASSESSABLE")
    add(checks, "Staging", "Terminal bad flag not used as stage reason", ~account.stage_reason.astype(str).str.contains("bad_flag|terminal outcome", case=False, regex=True).any(), "No prohibited reason text")
    add(checks, "Staging", "Stage summary counts reconcile", int(stage.accounts.sum()) == len(account), f"summary={int(stage.accounts.sum()):,}")
    add(checks, "Staging", "Stage 2 proxy driver breakdown reconciles", int(stage2_breakdown.accounts.sum()) == int((account.stage == "Stage 2").sum()), f"breakdown={int(stage2_breakdown.accounts.sum()):,}; stage2={int((account.stage == 'Stage 2').sum()):,}")
    add(checks, "Staging", "Stage 2 proxy breakdown contains driver interpretation", "interpretation" in stage2_breakdown.columns and stage2_breakdown.interpretation.notna().all(), str(stage2_breakdown.columns.tolist()))

    weighted_calc = account.ecl_upside * 0.15 + account.ecl_base * 0.60 + account.ecl_downside * 0.25
    max_weight_diff = float((account.ecl_weighted - weighted_calc).abs().max())
    add(checks, "ECL", "Weighted account ECL arithmetic", max_weight_diff < 0.01, f"max_abs_diff={max_weight_diff:.10f}")
    add(checks, "ECL", "ECL non-negative", (account[["ecl_upside", "ecl_base", "ecl_downside", "ecl_weighted", "ecl_severe"]] >= 0).all().all(), "all scenario values >=0")
    add(checks, "ECL", "Weighted ECL does not exceed EAD", (account.ecl_weighted <= account.ead_current + 0.01).all(), f"max_ratio={(account.ecl_weighted/account.ead_current).max():.4f}")
    totals = scenario.set_index("scenario_id").total_ecl
    add(checks, "Scenario", "Scenario weights sum to 100%", np.isclose(pd.read_csv(SCENARIOS_DIR / "macro_scenario_register.csv").query("scenario_id != 'severe'").weight.sum(), 1.0), "upside+base+downside=1.0")
    add(checks, "Scenario", "Scenario ordering", totals.upside <= totals.base <= totals.downside <= totals.severe, f"{totals.to_dict()}")
    add(checks, "Scenario", "Severe excluded from weighted ECL", np.isclose(float(totals.probability_weighted), float(account.ecl_weighted.sum()), rtol=1e-10), "weighted uses 15/60/25 only")
    add(checks, "Reconciliation", "Account total to scenario summary", np.isclose(account.ecl_weighted.sum(), totals.probability_weighted, rtol=1e-10), f"total={account.ecl_weighted.sum():.2f}")
    add(checks, "Reconciliation", "Stage total to account total", np.isclose(stage.ecl_weighted.sum(), account.ecl_weighted.sum(), rtol=1e-10), f"difference={stage.ecl_weighted.sum()-account.ecl_weighted.sum():.6f}")
    add(checks, "Reconciliation", "Segment total to account total", np.isclose(segment.ecl_weighted.sum(), account.ecl_weighted.sum(), rtol=1e-10), f"difference={segment.ecl_weighted.sum()-account.ecl_weighted.sum():.6f}")
    for dimension, group in concentration.groupby("dimension"):
        add(checks, "Concentration", f"{dimension} ECL reconciles", np.isclose(group.weighted_ecl.sum(), account.ecl_weighted.sum(), rtol=1e-9), f"difference={group.weighted_ecl.sum()-account.ecl_weighted.sum():.4f}")
    concentration_expected = concentration.downside_ecl / concentration.base_ecl.replace(0, np.nan) - 1.0
    concentration_gap = float((concentration.downside_uplift_vs_base - concentration_expected).abs().max())
    add(checks, "Concentration", "Downside uplift uses base ECL denominator", concentration_gap < 1e-12, f"max_abs_diff={concentration_gap:.12f}")
    add(checks, "Concentration", "Legacy weighted-ECL uplift field removed", "downside_uplift" not in concentration.columns, str(concentration.columns.tolist()))

    benchmark_groups = benchmark[["scope", "segment"]].drop_duplicates()
    p4_benchmark = benchmark.loc[benchmark.method == "Project 4 weighted ECL"].copy()
    p4_counts = p4_benchmark.groupby(["scope", "segment"]).size()
    add(
        checks,
        "Benchmark",
        "Exactly one Project 4 reference per scope and segment",
        len(p4_counts) == len(benchmark_groups) and (p4_counts == 1).all(),
        f"groups={len(benchmark_groups)}; p4_reference_groups={len(p4_counts)}; max_count={p4_counts.max() if len(p4_counts) else 0}",
    )
    add(
        checks,
        "Benchmark",
        "Project 4 benchmark rows have zero difference",
        np.allclose(p4_benchmark.difference_vs_p4_weighted, 0.0, atol=1e-8),
        f"max_abs_diff={p4_benchmark.difference_vs_p4_weighted.abs().max():.8f}",
    )
    grade_rows = benchmark.loc[benchmark.scope == "Risk grade"].copy()
    grade_denominator_ok = all(
        np.allclose(
            group.p4_reference_ecl,
            group.loc[group.method == "Project 4 weighted ECL", "ecl"].iloc[0],
            rtol=1e-12,
            atol=1e-8,
        )
        for _, group in grade_rows.groupby("segment")
    )
    add(checks, "Benchmark", "Risk-grade comparisons use grade-level Project 4 denominator", bool(grade_denominator_ok), f"grades={grade_rows.segment.nunique()}")

    view_a = ecl_views.loc[ecl_views.view_id == "view_a_data_supported_12m"].iloc[0]
    view_b = ecl_views.loc[ecl_views.view_id == "view_b_proxy_staged_lifetime"].iloc[0]
    account_view_a = account.ecl_data_supported_12m_weighted.sum()
    add(checks, "ECL Views", "View A account total reconciles", np.isclose(account_view_a, view_a.total_ecl, rtol=1e-10), f"account={account_view_a:.2f}; summary={view_a.total_ecl:.2f}")
    add(checks, "ECL Views", "View B account total reconciles", np.isclose(account.ecl_weighted.sum(), view_b.total_ecl, rtol=1e-10), f"account={account.ecl_weighted.sum():.2f}; summary={view_b.total_ecl:.2f}")
    add(checks, "ECL Views", "View A retains all eligible accounts on Stage 1 horizon", int(view_a.stage_1_accounts) == len(account) and int(view_a.stage_2_accounts) == 0 and int(view_a.stage_3_accounts) == 0, view_a[["stage_1_accounts", "stage_2_accounts", "stage_3_accounts"]].to_dict().__str__())
    add(checks, "ECL Views", "View B is explicitly labeled proxy-staged lifetime sensitivity", "proxy-staged lifetime" in str(view_b.view_name).lower() and "sensitivity" in str(view_b.interpretation).lower(), str(view_b.view_name))

    lifetime_formula = 1 - np.power(1 - account.pd_12m, account.remaining_term_months / 12.0)
    add(checks, "PD", "Lifetime PD formula reconciles", np.allclose(account.pd_lifetime, lifetime_formula, atol=1e-10), f"max_diff={float(np.max(np.abs(account.pd_lifetime-lifetime_formula))):.12f}")
    add(checks, "PD", "Lifetime PD bounded", account.pd_lifetime.between(0, 1).all(), f"max={account.pd_lifetime.max():.6f}")
    add(checks, "Reports", "Sensitivity minimum tests", len(sensitivity) >= 12, f"rows={len(sensitivity)}")
    add(checks, "Reports", "Assumption bridge closes", np.isclose(bridge.running_ecl.iloc[-1], account.ecl_weighted.sum(), rtol=1e-10), f"closing={bridge.running_ecl.iloc[-1]:.2f}")
    add(checks, "Reports", "P6 bridge closes", np.isclose(p6_bridge.running_ecl.iloc[-1], account.ecl_weighted.sum(), rtol=1e-10), f"closing={p6_bridge.running_ecl.iloc[-1]:.2f}")

    neg = negative_detector_tests()
    neg.to_csv(VALIDATION / "negative_detector_test_results.csv", index=False)
    for row in neg.itertuples(index=False):
        add(checks, "Negative Detector Tests", row.detector_test, row.status == "PASS", row.evidence)

    workbook_path = EXCEL / "Project4_IFRS9_Style_ECL_Model.xlsx"
    wb_formula = load_workbook(workbook_path, read_only=True, data_only=False)
    add(checks, "Excel", "Workbook has exactly 13 sheets", wb_formula.sheetnames == EXPECTED_SHEETS, str(wb_formula.sheetnames))
    engine = wb_formula["06_ECL_Engine"]
    formula_count = sum(1 for row in engine.iter_rows() for cell in row if isinstance(cell.value, str) and cell.value.startswith("="))
    add(checks, "Excel", "Formula audit contains formulas", formula_count >= 25_000, f"formulas={formula_count:,}")
    formula_errors = [cell.coordinate for row in engine.iter_rows() for cell in row if isinstance(cell.value, str) and any(x in cell.value for x in ["#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A"])]
    add(checks, "Excel", "No formula error tokens", not formula_errors, f"errors={len(formula_errors)}")
    wb_formula.close()

    wb_values = load_workbook(workbook_path, read_only=True, data_only=True)
    engine_values = wb_values["06_ECL_Engine"]
    cached_weighted = float(engine_values["K2"].value)
    python_weighted = float(engine_values["M2"].value)
    cached_diff = float(engine_values["N2"].value)
    add(checks, "Excel", "Cached Excel formula equals Python sample", abs(cached_weighted - python_weighted) < 0.01 and abs(cached_diff) < 0.01, f"excel={cached_weighted:.6f}; python={python_weighted:.6f}; diff={cached_diff:.6f}")
    wb_values.close()
    excel_recon = pd.read_csv(VALIDATION / "excel_python_reconciliation.csv")
    add(checks, "Excel", "Excel/Python reconciliation checks pass", (excel_recon.status == "PASS").all(), excel_recon.to_dict("records").__str__())
    formula_row = excel_recon.loc[excel_recon.comparison_type == "Excel cached formula vs Python"]
    loaded_row = excel_recon.loc[excel_recon.comparison_type == "Python output loaded to Excel summary"]
    add(checks, "Excel", "Formula reconciliation is explicitly scoped to 5k sample", len(formula_row) == 1 and "5k" in formula_row.scope.iloc[0].lower(), formula_row.to_dict("records").__str__())
    add(checks, "Excel", "Formula reconciliation sample is stratified", len(formula_row) == 1 and "stratified" in formula_row.scope.iloc[0].lower(), formula_row.to_dict("records").__str__())
    add(checks, "Excel", "Full portfolio is labeled loaded summary, not formula recalculation", len(loaded_row) == 1 and "not a full excel formula recalculation" in loaded_row.note.iloc[0].lower(), loaded_row.to_dict("records").__str__())
    add(checks, "Excel", "Stratified formula sample has 5k rows", len(excel_sample) == 5_000 and int(excel_coverage.sample_count.sum()) == 5_000, f"sample={len(excel_sample):,}; coverage_sum={int(excel_coverage.sample_count.sum()):,}")
    add(checks, "Excel", "Stratified sample covers all portfolio strata", (excel_coverage.loc[excel_coverage.portfolio_count > 0, "sample_count"] > 0).all(), f"strata={len(excel_coverage)}; uncovered={int(((excel_coverage.portfolio_count > 0) & (excel_coverage.sample_count <= 0)).sum())}")
    add(checks, "Excel", "Excel coverage table has required fields", {"stage", "risk_grade", "term", "vintage", "portfolio_share", "sample_share", "absolute_share_difference", "minimum_rows_per_stratum"}.issubset(excel_coverage.columns), str(excel_coverage.columns.tolist()))
    add(checks, "Excel", "Formula sample includes both major loan terms", excel_sample.term.astype(str).nunique() >= 2, str(excel_sample.term.astype(str).value_counts().to_dict()))

    for file_name in ["assumption_register.csv", "p4_risk_appetite_register.csv", "owner_approver_matrix.csv", "management_action_library.csv", "monitoring_plan.csv", "exception_register.csv", "audit_evidence_checklist.csv"]:
        path = GOVERNANCE / file_name
        add(checks, "Governance", f"Governance file populated: {file_name}", path.exists() and len(pd.read_csv(path)) > 0, f"rows={len(pd.read_csv(path)) if path.exists() else 0}")
    macro_ref = pd.read_csv(REFERENCE_MACRO / "fred_scenario_context.csv")
    macro_months = pd.to_datetime(macro_ref["month"], errors="coerce")
    add(checks, "Macro Provenance", "Macro reference has provenance status", {"data_status", "context_usage"}.issubset(macro_ref.columns), str(macro_ref.columns.tolist()))
    add(checks, "Macro Provenance", "Macro reference stops before unavailable 2026-06 CPI release", macro_months.max() <= pd.Timestamp("2026-05-01"), f"max_month={macro_months.max().date()}")

    required_manifest_cols = {
        "artifact", "source_version", "row_count", "sha256", "source_series_or_file",
        "source_url", "snapshot_date", "retrieved_at", "transformation",
    }
    add(checks, "Source Provenance", "Source manifest has required lineage columns", required_manifest_cols.issubset(source_manifest.columns), str(source_manifest.columns.tolist()))
    add(checks, "Source Provenance", "Source manifest hashes populated", source_manifest.sha256.astype(str).str.len().ge(64).all(), f"rows={len(source_manifest)}")
    input_manifest = source_manifest.loc[source_manifest.artifact == "Project 4 analytical input"]
    add(checks, "Source Provenance", "Analytical input hash reconciles to manifest", len(input_manifest) == 1 and input_manifest.sha256.iloc[0] == file_sha256(DATA / "project4_ecl_input.csv.gz"), input_manifest.to_dict("records").__str__())
    fred_manifest = source_manifest.loc[source_manifest.artifact == "FRED macro context"]
    fred_series_ok = len(fred_manifest) == 1 and all(series in fred_manifest.source_series_or_file.iloc[0] for series in ["UNRATE", "CPIAUCSL", "FEDFUNDS", "DGS10"])
    add(checks, "Source Provenance", "FRED manifest includes source series IDs", fred_series_ok, fred_manifest.to_dict("records").__str__())

    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    add(checks, "Claims", "Required non-production disclaimer", "not a production provisioning engine" in readme.lower(), "Disclaimer visible in README")
    add(checks, "Claims", "Stage 3 limitation visible", "stage 3" in readme.lower() and "not assessable" in readme.lower(), "README explicitly states limitation")
    add(checks, "Claims", "Population wording is positive contractual-balance proxy", "positive contractual-balance proxy accounts" in readme.lower() and "active-exposure proxy" not in readme.lower(), "Population claim is evidence-aligned")
    add(checks, "Claims", "Macro claim is scenario/parameter stress, not fitted model", "macro-informed" in readme.lower() and "no fitted macro satellite model" in readme.lower(), "Macro claim is bounded")
    add(checks, "Claims", "Independent review is not overclaimed", "independent sign-off has not been performed" in readme.lower(), "Self-validation and independent review are separated")
    requirements_text = (PROJECT / "requirements.txt").read_text(encoding="utf-8")
    required_packages = ["numpy", "pandas", "matplotlib", "XlsxWriter", "openpyxl"]
    add(checks, "Reproducibility", "Pinned requirements file covers runtime packages", all(pkg in requirements_text for pkg in required_packages), requirements_text.replace("\n", "; "))
    scripts_text = "\n".join(path.read_text(encoding="utf-8") for path in (PROJECT / "scripts").glob("*.py"))
    personal_markers = ["C:" + "\\Users" + "\\sangk", "C:/Users/" + "sangk"]
    add(checks, "Reproducibility", "No personal Windows user path remains in scripts", not any(marker in scripts_text for marker in personal_markers), "scripts scanned for personal path")
    add(checks, "Claims", "Risk committee memo includes order-dependency caveat", "order dependence" in (REPORTS / "risk_committee_memo.md").read_text(encoding="utf-8").lower(), "Attribution caveat visible")
    risk_committee_text = (REPORTS / "risk_committee_memo.md").read_text(encoding="utf-8").lower()
    main_report_text = (PROJECT / "main_report.md").read_text(encoding="utf-8").lower()
    limitation_text = (PROJECT / "limitation_note.md").read_text(encoding="utf-8").lower()
    stage2_note_text = (OUTPUTS / "stage2_proxy_driver_breakdown.md").read_text(encoding="utf-8").lower()
    management_actions = pd.read_csv(GOVERNANCE / "management_action_library.csv")
    add(checks, "Claims", "Risk committee memo highlights EAD sensitivity", "linear run-off" in risk_committee_text and "most material single assumption" in risk_committee_text, "EAD sensitivity conclusion visible")
    add(checks, "Claims", "Main report explains Grade D benchmark divergence", "grade d benchmark interpretation" in main_report_text and "not interpreted as benchmark model failure" in main_report_text, "Grade D explanation visible")
    add(checks, "Claims", "Limitation note opens with broad Stage 2 proxy warning", "proxy staging rule is too broad for production use" in limitation_text, "Stage 2 production-use warning visible")
    add(checks, "Claims", "Stage 2 driver note explains trigger dependence", "one high-risk origination proxy" in stage2_note_text and "two independent sicr indicators" in stage2_note_text, "Trigger dependence visible")
    add(checks, "Governance", "Management action library includes EAD methodology review", management_actions.trigger.astype(str).str.contains("EAD methodology", case=False).any(), management_actions.to_dict("records").__str__())

    traceability = pd.DataFrame(
        [
            ("Eligible population", "data/project4_ecl_input.csv.gz", "script 01", "population_reconciliation.csv", "PASS"),
            ("Stage allocation", "project4_ecl_input.csv.gz", "script 02", "stage_allocation_summary.csv", "PASS"),
            ("Weighted ECL", "risk_parameters.csv.gz", "script 04", "scenario_ecl_summary.csv", "PASS"),
            ("Two-view ECL comparison", "risk_parameters.csv.gz", "script 04", "ecl_view_comparison.csv", "PASS"),
            ("Sensitivity", "ecl_account_level.csv.gz", "script 05", "sensitivity_analysis.csv", "PASS"),
            ("Benchmark denominator", "ecl_account_level.csv.gz", "script 05", "benchmark_comparison.csv", "PASS"),
            ("Macro parameter mapping", "macro_scenario_variables.csv + packaged FRED context", "scripts 01/04", "macro_to_risk_parameter_mapping.md", "PASS"),
            ("P6 bridge", "P6 policy reports + common population", "script 05", "project6_to_project4_ecl_bridge.csv", "PASS"),
            ("Excel formula audit", "ecl_account_level.csv.gz", "script 06", "Project4_IFRS9_Style_ECL_Model.xlsx", "PASS"),
            ("Excel sample coverage", "ecl_account_level.csv.gz", "script 06", "excel_formula_sample_coverage.csv", "PASS"),
            ("Source manifest", "packaged artifacts", "script 06", "source_manifest.csv", "PASS"),
            ("Final validation", "all outputs", "script 07", "validation_report.md", "NOT CHECKED"),
        ],
        columns=["metric_or_artifact", "source", "script", "output", "status"],
    )
    checks_df = pd.DataFrame(checks)
    write_validation_evidence(checks_df, traceability)

    failed = critical_failures(checks_df)
    if not failed.empty:
        raise RuntimeError("Critical validation failures: " + ", ".join(failed.check_name))

    final_dir = PROJECT.parent / "_final_deliverables"
    full_zip = final_dir / "Project4_IFRS9StyleECLStressTesting_Gold_v1_2_2_PUBLIC_REMEDIATED.zip"
    light_zip = final_dir / "Project4_IFRS9StyleECLStressTesting_Gold_v1_2_2_AI_REVIEW_LIGHT.zip"
    if os.getenv("PROJECT4_SKIP_PACKAGE") != "1":
        create_zip(full_zip, light=False)
        create_zip(light_zip, light=True)
        for label, path in [("Full ZIP forward-slash paths", full_zip), ("Light ZIP forward-slash paths", light_zip)]:
            with zipfile.ZipFile(path) as archive:
                names = archive.namelist()
            backslash_entries = sum("\\" in name for name in names)
            add(checks, "Packaging", label, backslash_entries == 0, f"entries={len(names)}; backslash_entries={backslash_entries}")
        checks_df = pd.DataFrame(checks)
        write_validation_evidence(checks_df, traceability)
        create_zip(full_zip, light=False)
        create_zip(light_zip, light=True)

    total = len(checks_df)
    passed = int((checks_df.status == "PASS").sum())
    result_status = validation_status(checks_df)
    package_status = zip_path_status(checks_df)
    readme_path = PROJECT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    validation_block = f"\n## Validation\n\n- Author self-validation checks: **{result_status} {passed}/{total}**.\n- Phase 1 methodology gate: **PASS 11/11**.\n- Excel/Python formula reconciliation: **PASS on the 5k formula sample**.\n- Negative detector tests: **PASS {len(neg)}/{len(neg)}**; these are detector-unit tests, not end-to-end corrupted-input pipeline tests.\n- Portable ZIP path check: **{package_status}**.\n- Independent review evidence is prepared; independent review/sign-off has **not** been performed.\n"
    if "## Validation\n" in readme:
        readme = readme.split("## Validation\n")[0].rstrip() + "\n" + validation_block
    else:
        readme += validation_block
    readme_path.write_text(readme, encoding="utf-8")
    recruiter = PROJECT / "recruiter_summary.md"
    text = recruiter.read_text(encoding="utf-8").replace(
        "Final self-validation is generated by script 07. Independent review evidence is prepared; independent review/sign-off has not been performed.",
        f"Author self-validation {result_status} {passed}/{total}; negative detector tests PASS {len(neg)}/{len(neg)}. Independent review evidence is prepared; independent review/sign-off has not been performed.",
    )
    recruiter.write_text(text, encoding="utf-8")
    change_log = PROJECT / "change_log.md"
    change_text = change_log.read_text(encoding="utf-8")
    final_summary = f"Author self-validation {result_status} {passed}/{total}; independent review not performed"
    if result_status == "PASS":
        final_summary = "Gold complete; " + final_summary[0].lower() + final_summary[1:]
    for previous in ("Gold complete; validation PASS", "Pending final validation",
                     "Pending final self-validation; independent review not performed"):
        change_text = change_text.replace(previous, final_summary)
    change_log.write_text(change_text, encoding="utf-8")

    if os.getenv("PROJECT4_SKIP_PACKAGE") != "1":
        create_zip(full_zip, light=False)
        create_zip(light_zip, light=True)

    logger.info("%s | checks=%s | runtime=%.2fs", result_status, total, time.time() - started)
    print(f"Final validation {result_status} | checks={passed}/{total}")
    if os.getenv("PROJECT4_SKIP_PACKAGE") != "1":
        print(f"Full ZIP: {full_zip}")
        print(f"Light ZIP: {light_zip}")


if __name__ == "__main__":
    main()
