import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from metricas import exactitud, f1_macro  # noqa: E402


class TestMetricas(unittest.TestCase):
    def test_exactitud(self):
        self.assertAlmostEqual(exactitud([1, 0, 1, 1], [1, 0, 0, 1]), 0.75)

    def test_f1_macro(self):
        self.assertAlmostEqual(f1_macro(["a", "b", "a", "b"], ["a", "b", "b", "b"]), (2 / 3 + 0.8) / 2)

    def test_f1_macro_clase_nunca_predicha(self):
        self.assertAlmostEqual(f1_macro([0, 0, 1, 1], [0, 0, 0, 0]), (2 / 3 + 0) / 2)


if __name__ == "__main__":
    unittest.main()
