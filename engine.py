"""Vocabulary & general quiz engine with multiple question formats."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from database.db import get_db


QUESTION_TYPES = [
    "ar_to_bn",           # 1. Arabic → Bengali meaning
    "bn_to_ar",           # 2. Bengali → Arabic word
    "multiple_choice",    # 3. Multiple choice
    "fill_blank",         # 4. Fill in the blanks
    "match",              # 5. Match words with meanings
    "correct_selection",  # 6. Correct word selection
    "sentence_completion",# 7. Sentence completion
    "spelling",           # 8. Arabic spelling recognition
    "dialect_id",         # 11. Fusha vs Gulf identification
    "context",            # 12. Context-based
]


@dataclass
class Question:
    qtype: str
    prompt_bn: str
    prompt_ar: str = ""
    options: List[str] = field(default_factory=list)
    correct: str = ""
    correct_index: int = -1
    explanation_bn: str = ""
    vocab_id: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "qtype": self.qtype,
            "prompt_bn": self.prompt_bn,
            "prompt_ar": self.prompt_ar,
            "options": self.options,
            "correct": self.correct,
            "correct_index": self.correct_index,
            "explanation_bn": self.explanation_bn,
            "vocab_id": self.vocab_id,
            "metadata": self.metadata,
        }


async def get_vocab_pool(
    user_id: int,
    limit: int = 50,
    prefer_weak: bool = True,
    category: Optional[str] = None,
) -> List[Any]:
    db = get_db()
    if prefer_weak:
        rows = await db.fetchall(
            """
            SELECT v.*, s.status, s.incorrect_count
            FROM vocabulary v
            LEFT JOIN user_vocabulary_srs s ON s.vocabulary_id = v.id AND s.user_id = ?
            WHERE v.is_active = 1
            ORDER BY
                CASE WHEN s.status = 'difficult' THEN 0
                     WHEN s.status = 'learning' THEN 1
                     WHEN s.status IS NULL OR s.status = 'new' THEN 2
                     ELSE 3 END,
                COALESCE(s.incorrect_count, 0) DESC,
                RANDOM()
            LIMIT ?
            """,
            (user_id, limit),
        )
    else:
        sql = "SELECT * FROM vocabulary WHERE is_active = 1"
        params: list = []
        if category:
            sql += " AND category = ?"
            params.append(category)
        sql += " ORDER BY RANDOM() LIMIT ?"
        params.append(limit)
        rows = await db.fetchall(sql, tuple(params))
    return rows


def _distractors(pool: List[Any], correct_bn: str, n: int = 3) -> List[str]:
    others = [r["meaning_bn"] for r in pool if r["meaning_bn"] != correct_bn]
    random.shuffle(others)
    return others[:n]


def make_ar_to_bn(row, pool) -> Question:
    opts = [row["meaning_bn"]] + _distractors(pool, row["meaning_bn"])
    random.shuffle(opts)
    return Question(
        qtype="ar_to_bn",
        prompt_bn="এই আরবি শব্দের বাংলা অর্থ কী?",
        prompt_ar=row["arabic_harakat"] or row["arabic"],
        options=opts,
        correct=row["meaning_bn"],
        correct_index=opts.index(row["meaning_bn"]),
        explanation_bn=f"«{row['arabic']}» মানে «{row['meaning_bn']}»"
        + (f" (ইংরেজি: {row['meaning_en']})" if row["meaning_en"] else ""),
        vocab_id=row["id"],
    )


def make_bn_to_ar(row, pool) -> Question:
    opts = [row["arabic"]] + [r["arabic"] for r in pool if r["arabic"] != row["arabic"]][:3]
    random.shuffle(opts)
    return Question(
        qtype="bn_to_ar",
        prompt_bn=f"«{row['meaning_bn']}» এর আরবি শব্দ কোনটি?",
        options=opts,
        correct=row["arabic"],
        correct_index=opts.index(row["arabic"]),
        explanation_bn=f"সঠিক উত্তর: {row['arabic_harakat'] or row['arabic']}",
        vocab_id=row["id"],
    )


def make_multiple_choice(row, pool) -> Question:
    return make_ar_to_bn(row, pool)  # same structure, different framing


def make_dialect_id(row) -> Optional[Question]:
    gulf = row["gulf_variant"]
    fusha = row["fusha_variant"]
    if not gulf or not fusha or gulf == fusha:
        return None
    opts = [f"Gulf: {gulf}", f"Fusha: {fusha}"]
    random.shuffle(opts)
    # Ask which is Gulf
    return Question(
        qtype="dialect_id",
        prompt_bn=f"«{row['meaning_bn']}» এর জন্য কোনটি কাতারি/গাল্ফ রূপ?",
        prompt_ar=row["arabic"],
        options=opts,
        correct=f"Gulf: {gulf}",
        correct_index=opts.index(f"Gulf: {gulf}"),
        explanation_bn=(
            f"গাল্ফ/কাতারি: {gulf}\n"
            f"ফুসহা (MSA): {fusha}"
        ),
        vocab_id=row["id"],
    )


def make_fill_blank(row) -> Optional[Question]:
    example = row["example_ar"]
    if not example or row["arabic"] not in example:
        return None
    blanked = example.replace(row["arabic"], "______", 1)
    return Question(
        qtype="fill_blank",
        prompt_bn="শূন্যস্থান পূরণ করুন:",
        prompt_ar=blanked,
        options=[],
        correct=row["arabic"],
        explanation_bn=f"সঠিক শব্দ: {row['arabic_harakat'] or row['arabic']}\nঅর্থ: {row['meaning_bn']}",
        vocab_id=row["id"],
        metadata={"accept": [row["arabic"], row["arabic_harakat"] or ""]},
    )


def make_context(row) -> Optional[Question]:
    if not row["example_ar"]:
        return None
    return Question(
        qtype="context",
        prompt_bn="এই বাক্যে চিহ্নিত শব্দের অর্থ কী?",
        prompt_ar=row["example_ar"],
        options=[],
        correct=row["meaning_bn"],
        explanation_bn=f"«{row['arabic']}» = {row['meaning_bn']}",
        vocab_id=row["id"],
        metadata={"free_text": True},
    )


async def generate_quiz(
    user_id: int,
    num_questions: int = 10,
    difficulty: str = "mixed",
) -> List[Question]:
    pool = await get_vocab_pool(user_id, limit=max(40, num_questions * 4))
    if len(pool) < 4:
        return []

    questions: List[Question] = []
    used_ids = set()
    makers = [
        make_ar_to_bn,
        make_bn_to_ar,
        make_multiple_choice,
    ]

    attempts = 0
    while len(questions) < num_questions and attempts < num_questions * 5:
        attempts += 1
        row = random.choice(pool)
        if row["id"] in used_ids and len(pool) > num_questions:
            continue

        # Occasionally insert special types
        r = random.random()
        q: Optional[Question] = None
        if r < 0.15:
            q = make_dialect_id(row)
        elif r < 0.30:
            q = make_fill_blank(row)
        elif r < 0.40:
            q = make_context(row)
        if q is None:
            maker = random.choice(makers)
            q = maker(row, pool)

        if q:
            questions.append(q)
            used_ids.add(row["id"])

    random.shuffle(questions)
    return questions[:num_questions]


def check_answer(question: Question, user_answer: str) -> tuple[bool, str]:
    """Returns (is_correct, feedback_bn)."""
    ua = (user_answer or "").strip()
    if question.options and question.correct_index >= 0:
        # User may send index or text
        try:
            idx = int(ua) - 1
            if 0 <= idx < len(question.options):
                is_ok = idx == question.correct_index
            else:
                is_ok = ua == question.correct
        except ValueError:
            is_ok = ua == question.correct or ua in question.options and question.options.index(ua) == question.correct_index
    else:
        accept = question.metadata.get("accept") or [question.correct]
        is_ok = any(ua == a or ua.replace(" ", "") == (a or "").replace(" ", "") for a in accept if a)
        # Soft match for free text meaning
        if not is_ok and question.metadata.get("free_text"):
            is_ok = question.correct in ua or ua in question.correct

    if is_ok:
        feedback = "✅ সঠিক!\n" + question.explanation_bn
    else:
        feedback = f"❌ ভুল। সঠিক উত্তর: {question.correct}\n" + question.explanation_bn
    return is_ok, feedback
