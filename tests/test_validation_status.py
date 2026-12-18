import importlib.util
from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("ifrs_final_validator", SCRIPTS / "07_validate_final_outputs.py")
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)


class ValidationEvidence(unittest.TestCase):
    def evidence(self, root, validation_pass, zip_checks=()):
        checks = []
        validator.add(checks, "Data", "Synthetic eligibility", validation_pass, "fixture only")
        for label, status in zip_checks:
            validator.add(checks, "Packaging", label, status, "invented packaging check")
        trace = pd.DataFrame(
            [("Sensitivity", "PASS"), ("Final validation", "PASS")],
            columns=["metric_or_artifact", "status"],
        )
        validation = root / "validation"
        validation.mkdir()
        with patch.multiple(validator, VALIDATION=validation, PROJECT=root):
            validator.write_validation_evidence(pd.DataFrame(checks), trace)
        status = pd.read_csv(validation / "traceability_matrix.csv").set_index("metric_or_artifact").status
        return status, (validation / "validation_report.md").read_text()

    def test_failed_final_validation_is_not_recorded_as_pass(self):
        with TemporaryDirectory() as working:
            status, report = self.evidence(Path(working), False)
        self.assertEqual(status["Sensitivity"], "PASS")
        self.assertEqual(status["Final validation"], "FAIL")
        self.assertIn("## Result\n\n**FAIL**", report)
        self.assertIn("ZIP path portability: **NOT CHECKED**.", report)

    def test_validation_can_pass_without_claiming_skipped_zip_checks(self):
        with TemporaryDirectory() as working:
            status, report = self.evidence(Path(working), True)
        self.assertEqual(status["Final validation"], "PASS")
        self.assertIn("## Result\n\n**PASS**", report)
        self.assertIn("ZIP path portability: **NOT CHECKED**.", report)
        self.assertNotIn("ZIP path portability: **PASS**.", report)

    def test_two_zip_checks_are_required_to_report_portability_pass(self):
        full = ("Full ZIP forward-slash paths", True)
        light = ("Light ZIP forward-slash paths", True)
        for checks, expected in (([full], "INCOMPLETE"), ([full, light], "PASS"),
                                 ([full, (light[0], False)], "FAIL")):
            with self.subTest(expected=expected), TemporaryDirectory() as working:
                status, report = self.evidence(Path(working), True, checks)
                self.assertEqual(status["Final validation"], "FAIL" if expected == "FAIL" else "PASS")
                self.assertIn(f"ZIP path portability: **{expected}**.", report)
