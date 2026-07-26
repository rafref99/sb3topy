import math
import unittest

from engine.operators import div, letter_of, scratch_round, tonum


class EngineOperatorTests(unittest.TestCase):
    def test_letter_of_rejects_zero_and_out_of_range_indices(self):
        self.assertEqual(letter_of("Scratch", 0), "")
        self.assertEqual(letter_of("Scratch", -1), "")
        self.assertEqual(letter_of("Scratch", 8), "")

    def test_letter_of_uses_scratch_one_based_indices(self):
        self.assertEqual(letter_of("Scratch", 1), "S")
        self.assertEqual(letter_of("Scratch", 7), "h")

    def test_tonum_treats_numeric_nan_as_zero(self):
        self.assertEqual(tonum(float("nan")), 0)

    def test_scratch_round_preserves_infinity(self):
        self.assertTrue(math.isinf(scratch_round(float("inf"))))
        self.assertLess(scratch_round(float("-inf")), 0)

    def test_scratch_round_uses_javascript_tie_breaking(self):
        self.assertEqual(scratch_round(1.5), 2)
        self.assertEqual(scratch_round(-1.5), -1)

    def test_division_by_zero_uses_javascript_results(self):
        self.assertTrue(math.isnan(div(0, 0)))
        self.assertEqual(div(1, 0), float("inf"))
        self.assertEqual(div(-1, 0), float("-inf"))
        self.assertEqual(div(1, -0.0), float("-inf"))

    def test_round_casts_zero_divided_by_zero_back_to_zero(self):
        self.assertEqual(scratch_round(div(0, 0)), 0)


if __name__ == "__main__":
    unittest.main()
