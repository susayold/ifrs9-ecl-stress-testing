from __future__ import annotations

import time

import numpy as np
import pandas as pd

from project4_common import DATA, OUTPUTS, STAGE3_FALLBACK_LGD, get_logger, require_phase1_gate


def main() -> None:
    started = time.time()
    require_phase1_gate()
    logger = get_logger("03_build_lgd_ead_discount")
    frame = pd.read_csv(DATA / "staged_accounts.csv.gz", low_memory=False)

    frame["lgd_base"] = frame["lgd"].clip(0.0, 1.0)
    frame.loc[frame["stage"] == "Stage 3", "lgd_base"] = np.maximum(
        frame.loc[frame["stage"] == "Stage 3", "lgd_base"], STAGE3_FALLBACK_LGD
    )
    frame["lgd_source"] = "P3/P6 FICO-band portfolio proxy"
    frame["ead_current"] = frame["ead_current"].clip(lower=0.0)
    frame["ead_projection_method"] = "Constant current EAD base; linear run-off sensitivity"
    frame["eir_proxy"] = frame["effective_interest_rate"].clip(lower=0.0)
    frame["eir_source"] = "Observed contractual interest rate used as EIR proxy"
    frame["discount_factor_12m"] = 1.0 / (1.0 + frame["eir_proxy"])
    frame["discount_factor_remaining_term"] = 1.0 / np.power(
        1.0 + frame["eir_proxy"], frame["remaining_term_months"] / 12.0
    )
    frame.to_csv(DATA / "risk_parameters.csv.gz", index=False, compression="gzip")

    summary = (
        frame.groupby(["stage", "risk_grade"], dropna=False)
        .agg(
            accounts=("loan_id", "count"),
            ead_current=("ead_current", "sum"),
            avg_lgd=("lgd_base", "mean"),
            avg_eir=("eir_proxy", "mean"),
            avg_discount_12m=("discount_factor_12m", "mean"),
            avg_remaining_term=("remaining_term_months", "mean"),
        )
        .reset_index()
    )
    summary.to_csv(OUTPUTS / "lgd_ead_discount_summary.csv", index=False)

    logger.info("PASS | rows=%s | ead=%.2f | runtime=%.2fs", len(frame), frame.ead_current.sum(), time.time() - started)
    print(f"LGD/EAD/discount PASS | EAD={frame.ead_current.sum():,.2f}")


if __name__ == "__main__":
    main()
