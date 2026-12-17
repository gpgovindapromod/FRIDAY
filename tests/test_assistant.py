import unittest
from unittest.mock import patch

from backend.app.services.assistant import FRIDAYAssistant
from backend.app.services.info import calculate_math_expression
from backend.app.services.utilities import convert_length


class TestFridayAssistant(unittest.TestCase):
    def setUp(self):
        self.assistant = FRIDAYAssistant()

    def test_greeting_word_boundary(self):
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
        self.assertIn("Available commands:", resp)

    def test_time_natural_variations(self):
        for phrase in ["what is the current time", "What time is it?", "tell me the time"]:
            resp = self.assistant.process_command(phrase)
            self.assertIn("The current time is", resp)

    def test_math_natural_variations(self):
        for phrase in ["what is 12 + 8", "solve 10 * 5", "calculate 100 / 4"]:
            resp = self.assistant.process_command(phrase)
            self.assertIn("Result:", resp)

    def test_regex_ordering_and_casing(self):
        self.assertNotIn("Hello!", self.assistant.process_command("hey what's the weather in paris"))
        self.assertNotIn("The current time is", self.assistant.process_command("what is time complexity"))
        self.assertIn("The current time is", self.assistant.process_command("what time is it"))
        rem = self.assistant.process_command("remind me to Call Mom in 5 minutes")
        self.assertIsInstance(rem, dict)
        self.assertIn("Call Mom", rem["reply"])
        self.assertEqual(rem["action"]["seconds"], 300)
        self.assertIn("Which stock", self.assistant.process_command("stock price"))

    def test_define_wikipedia_and_weather_routing(self):
        with patch("backend.app.services.assistant.get_word_definition", return_value={"noun": ["exactness"]}) as mock_def:
            resp = self.assistant.process_command("what is the meaning of precision")
            mock_def.assert_called_once_with("precision")
            self.assertIn("Definition of 'precision'", resp)

        with patch("backend.app.services.assistant.search_wikipedia", return_value="According to Wikipedia: OpenCV is a library.") as mock_wiki:
            resp = self.assistant.process_command("tell me about opencv")
            mock_wiki.assert_called_once_with("opencv")
            self.assertIn("OpenCV", resp)

        with patch("backend.app.services.assistant.get_weather", return_value="Sunny 20C") as mock_weather:
            resp = self.assistant.process_command("what's the weather like in paris")
            mock_weather.assert_called_once_with("paris", "")
            self.assertIn("paris", resp)

    def test_task_commands(self):
        r = self.assistant.process_command("delete task 2")
        self.assertEqual(r["action"], {"type": "delete_task", "index": 2})
        r = self.assistant.process_command("done with task 1")
        self.assertEqual(r["action"]["type"], "complete_task")
        r = self.assistant.process_command("add task Buy Milk")
        self.assertEqual(r["action"]["type"], "add_task")


if __name__ == "__main__":
    unittest.main()
