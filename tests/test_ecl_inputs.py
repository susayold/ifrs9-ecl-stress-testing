"""Input-contract checks for the ECL engine; all accounts are synthetic."""
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from project4_common import calculate_ecl_vector


class EclInputs(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({
            "pd_12m": [.10, .10], "lgd_base": [.50, .50],
            "ead_current": [100., 100.], "eir_proxy": [0., 0.],
            "stage": ["Stage 1", "Stage 2"], "remaining_term_months": [24, 24],
        }, index=["fixture-a", "fixture-b"])

    def test_misaligned_override_is_not_applied_positionally(self):
        for override in (self.frame.stage.iloc[::-1], self.frame.stage.iloc[:1]):
            with self.subTest(index=list(override.index)):
                with self.assertRaisesRegex(ValueError, "index"):
                    calculate_ecl_vector(self.frame, stage_override=override)

    def test_aligned_override_keeps_account_horizons(self):
        stage = self.frame.stage.copy()
        stage.iloc[1] = "Stage 1"
        result = calculate_ecl_vector(self.frame, stage_override=stage)
        np.testing.assert_allclose(result, [5., 5.])

    def test_only_explicit_runoff_mode_is_used(self):
        with self.assertRaisesRegex(ValueError, "ead_mode"):
            calculate_ecl_vector(self.frame, ead_mode="liner")
        flat = calculate_ecl_vector(self.frame, ead_mode="constant")
        linear = calculate_ecl_vector(self.frame, ead_mode="linear")
        np.testing.assert_allclose(flat, [5., 9.5])
        self.assertTrue(np.all((linear > 0) & (linear < flat)))

    def test_invalid_stage_is_not_treated_as_lifetime(self):
        for value in ("Stage2", "Exception", None, pd.NA):
            stage = self.frame.stage.copy()
            stage.iloc[0] = value
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "quarantine"):
                    calculate_ecl_vector(self.frame.assign(stage=stage))
                with self.assertRaisesRegex(ValueError, "quarantine"):
                    calculate_ecl_vector(self.frame, stage_override=stage)
