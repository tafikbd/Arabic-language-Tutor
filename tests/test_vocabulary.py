import unittest

from services.vocabulary_engine import answer_matches, create_quiz, normalize_answer


CARDS = [
    {"id": 1, "arabic": "السَّلَام", "pronunciation_bn": "আস-সালাম", "meaning_bn": "শান্তি",
     "meaning_en": "peace", "language_type": "Fusha", "context_bn": "অভিবাদন",
     "example_ar": "السلام عليكم", "example_bn": "আপনার ওপর শান্তি", "alternatives": []},
    {"id": 2, "arabic": "هلا", "pronunciation_bn": "হালা", "meaning_bn": "হ্যালো",
     "meaning_en": "hello", "language_type": "Gulf/Qatari Arabic", "context_bn": "সাক্ষাৎ",
     "example_ar": "هلا شلونك", "example_bn": "হ্যালো, কেমন আছেন", "alternatives": []},
]


class VocabularyTests(unittest.TestCase):
    def test_answer_normalization_handles_tashkeel_and_punctuation(self):
        self.assertEqual("السلام عليكم", normalize_answer("السَّلَام، عَلَيْكُمْ!"))
        self.assertTrue(answer_matches("السَّلَام", "السلام"))

    def test_wrong_answers_do_not_match(self):
        self.assertFalse(answer_matches("বিদায়", "হ্যালো"))

    def test_all_quiz_modes_return_an_actual_answer_and_options(self):
        modes = ("ar_bn", "bn_ar", "pronunciation", "sentence", "missing",
                 "multiple_choice", "match", "listen", "situation", "construct", "dialect", "quick")
        for mode in modes:
            with self.subTest(mode=mode):
                quiz = create_quiz(CARDS, mode)
                self.assertIsNotNone(quiz)
                self.assertIn(quiz.expected, quiz.options)
                self.assertTrue(quiz.prompt)

    def test_empty_pool_has_no_quiz(self):
        self.assertIsNone(create_quiz([]))
