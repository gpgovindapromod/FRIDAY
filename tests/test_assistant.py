import unittest

from friday.assistant import FRIDAYAssistant
from friday.automations import convert_length
from friday.features import calculate_math_expression


class TestFridayAssistant(unittest.TestCase):
    def setUp(self):
        self.assistant = FRIDAYAssistant()

    def test_greeting_word_boundary(self):
        # "which" contains "hi" as a substring, should NOT trigger greeting
        resp = self.assistant.process_command("which planet is largest")
        self.assertNotIn("Hello!", resp)
        self.assertNotIn("Hi there!", resp)

    def test_calculate_math(self):
        self.assertEqual(calculate_math_expression("2 + 3 * 4"), "14")
        self.assertEqual(calculate_math_expression("10 x 5"), "50")
        self.assertEqual(calculate_math_expression("__import__('os')"), "Sorry, I could not calculate that.")

    def test_convert_length(self):
        self.assertAlmostEqual(convert_length(10, "meters", "cm"), 1000)
        self.assertIsNone(convert_length(10, "meters", "unknown"))

    def test_help_command(self):
        resp = self.assistant.process_command("help")
        self.assertIn("BASIC & FUN:", resp)

    def test_time_natural_variations(self):
        for phrase in ["what is the current time", "What time is it?", "tell me the time"]:
            resp = self.assistant.process_command(phrase)
            self.assertIn("The current time is", resp)

    def test_math_natural_variations(self):
        for phrase in ["what is 12 + 8", "solve 10 * 5", "calculate 100 / 4"]:
            resp = self.assistant.process_command(phrase)
            self.assertIn("Result:", resp)


if __name__ == "__main__":
    unittest.main()
