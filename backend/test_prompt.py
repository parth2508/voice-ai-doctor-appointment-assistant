import unittest

from bot import SYSTEM_PROMPT


class SystemPrompt(unittest.TestCase):
    def test_times_are_not_capped(self):
        self.assertNotIn("at most three options", SYSTEM_PROMPT)

    def test_agent_must_say_every_time_morning_and_afternoon(self):
        self.assertIn("say every time the tool returned for that day", SYSTEM_PROMPT)
        self.assertIn("grouped by morning and afternoon", SYSTEM_PROMPT)
        self.assertIn("Never skip a returned time", SYSTEM_PROMPT)

    def test_only_dates_are_limited(self):
        self.assertIn("name the days first (at most three)", SYSTEM_PROMPT)
        self.assertIn("more_dates", SYSTEM_PROMPT)

    def test_slots_still_come_only_from_the_tool(self):
        self.assertIn("Only offer slots that came from the check_doctor_availability tool", SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()