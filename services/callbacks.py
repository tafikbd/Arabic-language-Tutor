import re

QUIZ_MODES = {
    "ar_bn", "bn_ar", "pronunciation", "sentence", "missing", "multiple_choice",
    "match", "listen", "situation", "construct", "dialect", "quick",
}
MENU_ACTIONS = {
    "today", "vocabulary", "grammar", "spoken", "listening", "speak", "tutor",
    "roleplay", "revision", "quiz", "progress", "emergency", "settings",
}
SCENARIOS = {
    "airport", "taxi", "shopping", "restaurant", "accommodation", "hospital",
    "pharmacy", "supervisor", "colleague", "workplace", "leave", "problem", "emergency",
}


def parse_callback(data: str) -> list[str]:
    parts = data.split("|")
    if not parts:
        raise ValueError("Empty callback.")
    route = parts[0]
    valid = False
    if route == "answer" and len(parts) == 3:
        valid = bool(re.fullmatch(r"[a-f0-9]{12}", parts[1]) and parts[2].isdigit())
    elif route == "rating" and len(parts) == 3:
        valid = bool(re.fullmatch(r"[a-f0-9]{12}", parts[1]) and
                     parts[2] in {"again", "hard", "good", "easy"})
    elif route in {"quiznext", "quizmode"} and len(parts) == 2:
        valid = parts[1] in QUIZ_MODES or (route == "quiznext" and parts[1] == "mixed")
    elif route == "lesson" and len(parts) == 4 and parts[1] == "next":
        valid = parts[2].isdigit() and 1 <= int(parts[2]) <= 45 and parts[3].isdigit() and 0 <= int(parts[3]) < 13
    elif route == "menu" and len(parts) == 2:
        valid = parts[1] in MENU_ACTIONS
    elif route == "roleplay" and len(parts) == 2:
        valid = parts[1] == "stop" or parts[1] in SCENARIOS
    elif route == "setting" and len(parts) == 3:
        valid = parts[1] in {"daily_word_target", "study_minutes"} and parts[2] in {"plus", "minus"}
    elif route == "noop" and len(parts) == 1:
        valid = True
    if not valid:
        raise ValueError("Unsupported or malformed callback.")
    return parts
