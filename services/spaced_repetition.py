from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class ReviewState:
    repetitions: int = 0
    ease_factor: float = 2.5
    interval_days: int = 0


def schedule_review(
    state: ReviewState, rating: str, today: date | None = None
) -> tuple[ReviewState, date]:
    """SM-2 scheduling with Again/Hard/Good/Easy ratings."""
    normalized = rating.strip().lower()
    if normalized not in {"again", "hard", "good", "easy"}:
        raise ValueError(f"Unsupported review rating: {rating}")
    today = today or date.today()
    ef = max(1.3, state.ease_factor)
    if normalized == "again":
        updated = ReviewState(0, max(1.3, ef - 0.2), 1)
    elif normalized == "hard":
        interval = 1 if state.repetitions == 0 else max(1, round(max(1, state.interval_days) * 1.2))
        updated = ReviewState(state.repetitions + 1, max(1.3, ef - 0.15), interval)
    else:
        multiplier = {"good": 1.0, "easy": 1.3}[normalized]
        if state.repetitions == 0:
            interval = 1
        elif state.repetitions == 1:
            interval = 6
        else:
            interval = max(1, round(max(1, state.interval_days) * ef * multiplier))
        if normalized == "easy":
            ef += 0.15
        updated = ReviewState(state.repetitions + 1, ef, interval)
    return updated, today + timedelta(days=updated.interval_days)
