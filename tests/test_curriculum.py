import unittest
from pathlib import Path

from services.curriculum import REQUIRED_SECTIONS, load_curriculum


ROOT = Path(__file__).resolve().parents[1]


class CurriculumTests(unittest.TestCase):
    def test_all_45_days_and_sections_are_complete(self):
        lessons = load_curriculum(ROOT / "data" / "curriculum.json")
        self.assertEqual(list(range(1, 46)), [lesson["day"] for lesson in lessons])
        for lesson in lessons:
            for section in REQUIRED_SECTIONS:
                self.assertTrue(lesson[section], f"day {lesson['day']} missing {section}")
            self.assertGreaterEqual(len(lesson["new_vocabulary"]), 4)

    def test_module_ranges_match_course_plan(self):
        lessons = load_curriculum(ROOT / "data" / "curriculum.json")
        self.assertTrue(all(x["module"] == "Arabic Foundation" for x in lessons[0:5]))
        self.assertTrue(all(x["module"] == "Basic Conversation" for x in lessons[5:10]))
        self.assertTrue(all(x["module"] == "Daily Qatar Life" for x in lessons[10:21]))
        self.assertTrue(all(x["module"] == "Workplace Arabic" for x in lessons[21:31]))
        self.assertTrue(all(x["module"] == "Listening and Speaking Intensive" for x in lessons[31:36]))
        self.assertTrue(all(x["module"] == "Reading, Writing and Grammar" for x in lessons[36:40]))
        self.assertTrue(all(x["module"] == "Qatar Simulation and Final Assessment" for x in lessons[40:45]))
