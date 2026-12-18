from __future__ import annotations

import logging
import math
from numbers import Real
from logging.handlers import RotatingFileHandler
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT = Path(__file__).resolve().parents[1]
PORTFOLIO_ROOT = PROJECT.parent
DATA_CORE_ENV = os.getenv("FINANCIAL_RISK_DATA_CORE")
DATA_CORE = Path(DATA_CORE_ENV) if DATA_CORE_ENV else None
PROJECT6 = PORTFOLIO_ROOT / "06_RiskSystemRuleImplementation"
SOURCE_PLAN = Path(os.getenv("PROJECT4_MASTER_PLAN", str(PROJECT / "MASTER_PLAN_v1_2_LOCKED_FOR_BUILD.md")))

DATA_CONTRACT = PROJECT / "data_contract"
DATA = PROJECT / "data"
SAMPLE = DATA / "sample"
INPUTS = PROJECT / "inputs"
REFERENCE_PROJECT6 = INPUTS / "reference_project6"
REFERENCE_MACRO = INPUTS / "reference_macro"
METHODOLOGY = PROJECT / "methodology"
SCENARIOS_DIR = PROJECT / "scenarios"
OUTPUTS = PROJECT / "outputs"
REPORTS = PROJECT / "reports"
GOVERNANCE = PROJECT / "governance"
VALIDATION = PROJECT / "validation"
EXCEL = PROJECT / "excel"
LOGS = PROJECT / "logs"

REPORTING_DATE = pd.Timestamp("2018-12-31")
PROJECT_VERSION = "1.2.2"
METHODOLOGY_VERSION = "1.2"
WATCHLIST_PD_THRESHOLD = 0.20
ABSOLUTE_PD_SENSITIVITY = 0.15
RELATIVE_SICR_MULTIPLIER = 3.0
ABSOLUTE_PD_INCREASE = 0.05
STAGE3_FALLBACK_LGD = 0.80


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    name: str
    weight: float
    pd_multiplier: float
    lgd_multiplier: float
    ead_multiplier: float
    weighted: bool
    description: str


SCENARIOS = (
    Scenario("upside", "Upside", 0.15, 0.80, 0.90, 0.98, True, "Stronger growth and lower unemployment"),
    Scenario("base", "Base", 0.60, 1.00, 1.00, 1.00, True, "Central expectation"),
    Scenario("downside", "Downside", 0.25, 1.35, 1.15, 1.03, True, "Slower growth and higher unemployment"),
    Scenario("severe", "Severe", 0.00, 2.00, 1.30, 1.08, False, "Tail event reported separately"),
)


def ensure_dirs() -> None:
    for path in (
        DATA_CONTRACT,
        DATA,
        SAMPLE,
        INPUTS,
        REFERENCE_PROJECT6,
        REFERENCE_MACRO,
        METHODOLOGY,
        SCENARIOS_DIR,
        OUTPUTS,
        REPORTS,
        GOVERNANCE,
        VALIDATION,
        EXCEL,
        LOGS,
    ):
        path.mkdir(parents=True, exist_ok=True)


def get_logger(step: str) -> logging.Logger:
    ensure_dirs()
    logger = logging.getLogger(f"project4.{step}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        handler = RotatingFileHandler(
            LOGS / "project4_pipeline.log",
            maxBytes=2_000_000,
            backupCount=2,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s"))
        logger.addHandler(handler)
    return logger


def write_markdown(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def require_phase1_gate() -> None:
    gate_path = VALIDATION / "phase1_methodology_gate.csv"
    if not gate_path.exists():
        raise RuntimeError("Phase 1 methodology gate does not exist. Run script 01 first.")
    gate = pd.read_csv(gate_path)
    failed = gate[(gate["critical"] == "Yes") & (gate["status"] != "PASS")]
    if not failed.empty:
        names = ", ".join(failed["check_name"].astype(str))
        raise RuntimeError(f"Phase 1 methodology gate failed: {names}")


def contractual_balance(
    principal: pd.Series,
    annual_rate: pd.Series,
    installment: pd.Series,
    months_paid: pd.Series,
    term_months: pd.Series,
) -> pd.Series:
    p = principal.to_numpy(dtype=float)
    annual = annual_rate.to_numpy(dtype=float)
    payment = installment.to_numpy(dtype=float)
    k = np.minimum(months_paid.to_numpy(dtype=float), term_months.to_numpy(dtype=float))
    monthly = annual / 12.0
    growth = np.power(1.0 + monthly, k)
    balance = np.where(
        monthly > 1e-12,
        p * growth - payment * (growth - 1.0) / monthly,
        p - payment * k,
    )
    balance = np.where(k >= term_months.to_numpy(dtype=float), 0.0, balance)
    return pd.Series(np.clip(balance, 0.0, p), index=principal.index)


def calculate_ecl_vector(
    frame: pd.DataFrame,
    *,
    pd_multiplier: float = 1.0,
    lgd_multiplier: float = 1.0,
    ead_multiplier: float = 1.0,
    eir_shift: float = 0.0,
    ead_mode: str = "constant",
    stage_override: pd.Series | None = None,
    flat_lgd: float | None = None,
    apply_discount: bool = True,
) -> np.ndarray:
    annual_pd = np.clip(frame["pd_12m"].to_numpy(dtype=float) * pd_multiplier, 0.000001, 0.9999)
    monthly_hazard = 1.0 - np.power(1.0 - annual_pd, 1.0 / 12.0)
    lgd = (
        np.full(len(frame), flat_lgd, dtype=float)
        if flat_lgd is not None
        else frame["lgd_base"].to_numpy(dtype=float)
    )
    lgd = np.clip(lgd * lgd_multiplier, 0.0, 1.0)
    ead = np.maximum(frame["ead_current"].to_numpy(dtype=float) * ead_multiplier, 0.0)
    eir = np.maximum(frame["eir_proxy"].to_numpy(dtype=float) + eir_shift, 0.0)
    stage = (stage_override if stage_override is not None else frame["stage"]).astype(str).to_numpy()
    remaining = frame["remaining_term_months"].to_numpy(dtype=int)
    horizon = np.where(stage == "Stage 1", np.minimum(remaining, 12), remaining)
    horizon = np.where(stage == "Stage 3", 0, np.maximum(horizon, 0)).astype(int)

    result = np.zeros(len(frame), dtype=float)
    if ead_mode == "constant":
        monthly_discount = np.power(1.0 + eir, -1.0 / 12.0) if apply_discount else np.ones(len(frame))
        ratio = (1.0 - monthly_hazard) * monthly_discount
        denominator = 1.0 - ratio
        geometric = np.where(
            horizon > 0,
            monthly_hazard
            * monthly_discount
            * (1.0 - np.power(ratio, horizon))
            / np.where(np.abs(denominator) < 1e-12, 1.0, denominator),
            0.0,
        )
        result = lgd * ead * geometric
    else:
        survival = np.ones(len(frame), dtype=float)
        max_horizon = int(horizon.max(initial=0))
        for month in range(1, max_horizon + 1):
            active = horizon >= month
            marginal_pd = survival * monthly_hazard
            denominator = np.maximum(horizon, 1)
            projected_ead = ead * np.maximum(1.0 - (month - 1) / denominator, 0.0)
            discount = np.power(1.0 + eir, -(month / 12.0)) if apply_discount else 1.0
            result += active * marginal_pd * lgd * projected_ead * discount
            survival *= 1.0 - monthly_hazard

    stage3 = stage == "Stage 3"
    if stage3.any():
        result[stage3] = ead[stage3] * np.maximum(lgd[stage3], STAGE3_FALLBACK_LGD)
    return result


def scenario_weights(weights: dict[str, float] | None = None) -> dict[str, float]:
    """Validate explicit probabilities. Tail stress is not in the weighted view."""
    defaults = {s.scenario_id: s.weight for s in SCENARIOS if s.weighted}
    selected = defaults if weights is None else weights
    if not isinstance(selected, dict) or selected.keys() != defaults.keys():
        raise ValueError("Scenario weights must name exactly upside, base and downside")
    if any(
        isinstance(weight, bool) or not isinstance(weight, Real)
        or not math.isfinite(weight) or not 0 <= weight <= 1
        for weight in selected.values()
    ):
        raise ValueError("Scenario weights must be finite probabilities in [0, 1]")
    if not math.isclose(math.fsum(selected.values()), 1.0, rel_tol=0.0, abs_tol=1e-12):
        raise ValueError("Scenario weights must sum to 1")
    return {key: selected[key] for key in defaults}


def weighted_ecl_from_columns(
    frame: pd.DataFrame, weights: dict[str, float] | None = None, *, prefix: str = "ecl_"
) -> pd.Series:
    return sum(frame[f"{prefix}{scenario}"] * weight for scenario, weight in scenario_weights(weights).items())


def money(value: float) -> str:
    value = float(value)
    if abs(value) >= 1_000_000_000:
        return f"${value / 1_000_000_000:,.2f}B"
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.1f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.1f}K"
    return f"${value:,.0f}"


def pct(value: float) -> str:
    return f"{float(value):.2%}"
