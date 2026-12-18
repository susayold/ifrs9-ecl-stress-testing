"""Scenario contracts exercised with synthetic ECL rows only."""
import importlib.util
from pathlib import Path
import sys
import unittest

import pandas as pd

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from project4_common import scenario_weights, weighted_ecl_from_columns

spec = importlib.util.spec_from_file_location(
    "sensitivity_test_module", SCRIPTS / "05_build_sensitivity_movement_and_benchmarks.py"
)
sensitivity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sensitivity)


class ScenarioWeightTests(unittest.TestCase):
    def test_rejects_bad_weight_maps_before_any_account_calculation(self):
        bad = (
            {},
            {"base": 1},
            {"upside": 0.15, "base": 0.65, "downside": 0.25},
            {"upside": -0.15, "base": 0.90, "downside": 0.25},
            {"upside": float("nan"), "base": 0.75, "downside": 0.25},
            {"upside": float("inf"), "base": 0.75, "downside": 0.25},
            {"upside": True, "base": 0, "downside": 0},
            {"upside": 0.15, "base": 0.60, "downside": 0.25, "severe": 0},
        )
        for weights in bad:
            with self.subTest(weights=weights):
                with self.assertRaisesRegex(ValueError, "[Ww]eights"):
                    weighted_ecl_from_columns(pd.DataFrame(), weights)
                with self.assertRaisesRegex(ValueError, "[Ww]eights"):
                    sensitivity.weighted_total(pd.DataFrame(), weights=weights)

    def test_both_views_share_defaults_but_not_their_input_columns(self):
        frame = pd.DataFrame({
            "ecl_upside": [10.], "ecl_base": [20.], "ecl_downside": [40.], "ecl_severe": [800.],
            "ecl_data_supported_12m_upside": [5.], "ecl_data_supported_12m_base": [10.],
            "ecl_data_supported_12m_downside": [20.], "ecl_data_supported_12m_severe": [400.],
        })
        self.assertEqual(scenario_weights(), {"upside": .15, "base": .60, "downside": .25})
        self.assertAlmostEqual(weighted_ecl_from_columns(frame).iloc[0], 23.5)
        self.assertAlmostEqual(
            weighted_ecl_from_columns(frame, prefix="ecl_data_supported_12m_").iloc[0], 11.75
        )
        self.assertAlmostEqual(
            weighted_ecl_from_columns(frame, {"upside": 0, "base": 1, "downside": 0}).iloc[0], 20.
        )

    def test_downside_sensitivity_increases_synthetic_ecl(self):
        frame = pd.DataFrame({
            "pd_12m": [.10, .20], "pd_origination_proxy": [.10, .20], "lgd_base": [.50, .55],
            "ead_current": [100., 200.], "eir_proxy": [.05, .10],
            "stage": ["Stage 1", "Stage 2"], "remaining_term_months": [12, 24],
        })
        report = sensitivity.build_sensitivities(frame)
        row = report.loc[report.assumption.eq("Downside scenario weight")].iloc[0]
        self.assertGreater(row.new_ecl, row.base_ecl)
        from project4_common import SCENARIOS, calculate_ecl_vector
        totals = {
            s.scenario_id: calculate_ecl_vector(
                frame, pd_multiplier=s.pd_multiplier, lgd_multiplier=s.lgd_multiplier,
                ead_multiplier=s.ead_multiplier,
            ).sum()
            for s in SCENARIOS if s.weighted
        }
        self.assertAlmostEqual(row.base_ecl, .15 * totals["upside"] + .60 * totals["base"] + .25 * totals["downside"])
        self.assertAlmostEqual(row.new_ecl, .15 * totals["upside"] + .45 * totals["base"] + .40 * totals["downside"])
