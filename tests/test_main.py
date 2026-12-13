import unittest
from main import safe_calculate, convert_units, analyze_text

class CoreTests(unittest.TestCase):
    def test_safe_calculator(self):
        self.assertEqual(safe_calculate("(2**6 * 8) / 16"), 32)
        self.assertEqual(safe_calculate("5 + 7 * 2"), 19)

    def test_calculator_rejects_code(self):
        with self.assertRaises(ValueError):
            safe_calculate("__import__('os').system('echo no')")

    def test_unit_conversion(self):
        self.assertEqual(convert_units("7.5 km m"), "7.5 km = 7500 m")
        self.assertEqual(convert_units("250 g kg"), "250 g = 0.25 kg")

    def test_text_analysis(self):
        result = analyze_text("Merhaba dünya.\n\nİkinci paragraf!")
        self.assertEqual(result["words"], 4)
        self.assertEqual(result["sentences"], 2)
        self.assertEqual(result["paragraphs"], 2)

if __name__ == "__main__":
    unittest.main()
