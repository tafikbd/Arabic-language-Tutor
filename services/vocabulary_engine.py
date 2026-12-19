import random
import re
import unicodedata
from dataclasses import dataclass


def normalize_answer(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "").strip().casefold()
    value = re.sub(r"[\u064b-\u065f\u0670]", "", value)
    value = value.replace("ـ", "")
    value = "".join(
        " " if unicodedata.category(char).startswith(("P", "S")) else char
        for char in value
    )
    value = re.sub(r"[^\w\u0600-\u06ff]+", " ", value)
    return " ".join(value.split())


def answer_matches(answer: str, expected: str, alternatives: list[str] | None = None) -> bool:
    answer_n = normalize_answer(answer)
    accepted = [expected, *(alternatives or [])]
    return bool(answer_n) and any(answer_n == normalize_answer(item) for item in accepted)


@dataclass(frozen=True)
class Quiz:
    mode: str
    prompt: str
    expected: str
    options: tuple[str, ...]
    explanation: str
    vocabulary_id: int


def create_quiz(cards: list[dict], mode: str = "mixed", rng=None) -> Quiz | None:
    if not cards:
        return None
    rng = rng or random
    card = rng.choice(cards)
    all_modes = (
        "ar_bn", "bn_ar", "pronunciation", "sentence", "missing",
        "multiple_choice", "match", "listen", "situation", "construct",
        "dialect", "quick",
    )
    selected = rng.choice(all_modes) if mode == "mixed" else mode
    if selected not in all_modes:
        selected = "ar_bn"

    if selected == "bn_ar":
        prompt, expected, field = f"এর আরবি কী?\n{card['meaning_bn']}", card["arabic"], "arabic"
    elif selected == "pronunciation":
        prompt, expected, field = f"বাংলা উচ্চারণ লিখুন:\n{card['arabic']}", card["pronunciation_bn"], "pronunciation_bn"
    elif selected in {"sentence", "construct"}:
        prompt = f"বাংলা বাক্যটি আরবিতে বলুন:\n{card['example_bn']}"
        expected, field = card["example_ar"], "example_ar"
    elif selected == "missing":
        masked = card["arabic"][:1] + "…" * max(1, len(card["arabic"]) - 1)
        prompt = f"শূন্যস্থান পূরণ করুন: {masked}"
        expected, field = card["arabic"], "arabic"
    elif selected == "situation":
        prompt = f"পরিস্থিতি: {card['context_bn']}\nকোন শব্দটি শিখেছেন?"
        expected, field = card["arabic"], "arabic"
    elif selected == "dialect":
        prompt = f"{card['arabic']} — এটি কোন ধরনের আরবি?"
        expected, field = card["language_type"], "language_type"
    elif selected == "listen":
        prompt, expected, field = "🔊 শুনুন এবং বাংলা অর্থ বেছে নিন।", card["meaning_bn"], "meaning_bn"
    elif selected == "quick":
        prompt, expected, field = f"দ্রুত বলুন: {card['arabic']}", card["meaning_bn"], "meaning_bn"
    else:
        prompt, expected, field = f"অর্থ বলুন:\n{card['arabic']}", card["meaning_bn"], "meaning_bn"
    candidates = [str(c[field]) for c in cards if c["id"] != card["id"] and c.get(field)]
    if selected == "dialect":
        options = ["Fusha", "Gulf/Qatari Arabic"]
    else:
        options = list(dict.fromkeys([expected, *rng.sample(candidates, min(3, len(set(candidates))))]))
    rng.shuffle(options)
    return Quiz(
        selected, prompt, expected, tuple(options),
        f"{card['arabic']} = {card['meaning_bn']}\nউদাহরণ: {card['example_ar']}\n"
        f"অর্থ: {card['example_bn']}",
        int(card["id"]),
    )
