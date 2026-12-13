import unittest

from precios import con_iva


class Iva(unittest.TestCase):
    def test_con_iva(self):
        self.assertAlmostEqual(con_iva(100), 119)


if __name__ == "__main__":
    unittest.main()
