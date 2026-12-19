"""SM-2 Spaced Repetition Algorithm implementation."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional


@dataclass
class SM2Result:
    ease_factor: float
    interval_days: int
    repetitions: int
    status: str
    next_review_date: str


def calculate_sm2(
    quality: int,
    ease_factor: float = 2.5,
    interval_days: int = 0,
    repetitions: int = 0,
    today: Optional[date] = None,
) -> SM2Result:
    """
    quality: 0-5 (0=complete blackout, 5=perfect response)
    Returns updated SM-2 parameters.
    """
    if quality < 0 or quality > 5:
        raise ValueError("quality must be 0-5")

    today = today or date.today()
    ef = ease_factor
    interval = interval_days
    reps = repetitions

    if quality < 3:
        # Failed recall — reset
        reps = 0
        interval = 1
        status = "difficult" if quality <= 1 else "learning"
    else:
        if reps == 0:
            interval = 1
        elif reps == 1:
            interval = 6
        else:
            interval = max(1, round(interval * ef))
        reps += 1
        if reps >= 5 and quality >= 4:
            status = "mastered"
        elif reps >= 2:
            status = "review"
        else:
            status = "learning"

    # Update ease factor
    ef = ef + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    if ef < 1.3:
        ef = 1.3

    next_date = today + timedelta(days=interval)
    return SM2Result(
        ease_factor=round(ef, 2),
        interval_days=interval,
        repetitions=reps,
        status=status,
        next_review_date=next_date.isoformat(),
    )


def quality_from_correct(is_correct: bool, response_time_hint: Optional[str] = None) -> int:
    """Map simple correct/incorrect (+ optional speed) to SM-2 quality."""
    if not is_correct:
        return 1
    if response_time_hint == "slow":
        return 3
    if response_time_hint == "fast":
        return 5
    return 4
