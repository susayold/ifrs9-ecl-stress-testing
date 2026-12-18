"""Synthetic edge cases for the Step 05 reverse-stress narrative."""
import importlib.util
import math
from pathlib import Path
import unittest
import sys

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location(
    "ifrs_stage2_wording", SCRIPTS / "05_build_sensitivity_movement_and_benchmarks.py"
)
step05 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(step05)


class Stage2ThresholdWording(unittest.TestCase):
    def test_below_equal_and_above_use_the_correct_relation(self):
        for share, percent, relation in (
            (.20, "20.00%", "below"), (.25, "25.00%", "at"), (.30, "30.00%", "above")
        ):
            with self.subTest(share=share):
                note = step05.stage2_threshold_note(share)
                self.assertIn(f"**{percent}**", note)
                self.assertIn(f"unrounded share is {relation} the illustrative 25% threshold", note)
                self.assertIn("red only above it", note)
                self.assertIn("not observed SICR", note)
                self.assertEqual("too broad for production use" in note, share > .25)

    def test_rounded_display_does_not_move_the_strict_boundary(self):
        just_over = math.nextafter(.25, 1.)
        note = step05.stage2_threshold_note(just_over)
        self.assertIn("**25.00%**", note)
        self.assertIn("The unrounded share is above", note)
