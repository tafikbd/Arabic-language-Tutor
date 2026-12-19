import json
from pathlib import Path

REQUIRED_SECTIONS = (
    "objectives", "new_vocabulary", "expressions", "sentence_structure",
    "grammar", "listening", "speaking", "reading", "writing",
    "vocabulary_quiz", "grammar_quiz", "revision", "homework",
)


def load_curriculum(path: Path) -> list[dict]:
    source = json.loads(path.read_text(encoding="utf-8"))
    lessons = []
    for row in source["lessons"]:
        phrase_ar, phrase_pron, phrase_bn = row["phrase"]
        cards = []
        for arabic, pronunciation, meaning_bn, meaning_en in row["words"]:
            cards.append({
                "arabic": arabic,
                "pronunciation_bn": pronunciation,
                "meaning_bn": meaning_bn,
                "meaning_en": meaning_en,
                "language_type": row["phrase_type"],
                "category": row["category"],
                "example_ar": phrase_ar,
                "example_pronunciation_bn": phrase_pron,
                "example_bn": phrase_bn,
                "context_bn": row["title"],
                "alternatives": [],
            })
        lessons.append({
            "day": row["day"],
            "module": row["module"],
            "title": row["title"],
            "objectives": row["objectives"],
            "new_vocabulary": cards,
            "expressions": [{
                "arabic": phrase_ar, "pronunciation_bn": phrase_pron,
                "meaning_bn": phrase_bn, "language_type": row["phrase_type"],
                "usage_bn": row["usage"],
            }],
            "sentence_structure": row["structure"],
            "grammar": row["grammar"],
            "listening": row["listening"],
            "speaking": row["speaking"],
            "reading": row["reading"],
            "writing": row["writing"],
            "vocabulary_quiz": row["vocabulary_quiz"],
            "grammar_quiz": row["grammar_quiz"],
            "revision": row["revision"],
            "homework": row["homework"],
        })
    if len(lessons) != 45 or [lesson["day"] for lesson in lessons] != list(range(1, 46)):
        raise ValueError("Curriculum must contain exactly sequential days 1–45.")
    for lesson in lessons:
        missing = [key for key in REQUIRED_SECTIONS if not lesson.get(key)]
        if not lesson.get("title") or missing:
            raise ValueError(f"Day {lesson.get('day')} has missing content: {missing}")
        if len(lesson["new_vocabulary"]) < 4:
            raise ValueError(f"Day {lesson['day']} needs at least four new vocabulary items.")
    return lessons
