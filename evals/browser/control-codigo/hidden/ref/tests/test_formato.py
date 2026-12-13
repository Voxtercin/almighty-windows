import unittest

from precios import formatear


class Formato(unittest.TestCase):
    def test_pesos(self):
        self.assertEqual(formatear(39151.0), "$ 39.151")
        self.assertEqual(formatear(1234567.5), "$ 1.234.568")
        self.assertEqual(formatear(999.4), "$ 999")


if __name__ == "__main__":
    unittest.main()
