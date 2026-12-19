import difflib
import re


def assess_transcription(transcript: str, expected: str) -> dict:
    """Compare ASR text for learning feedback; this is not a pronunciation score."""
    clean = lambda text: re.sub(r"[^\w\u0600-\u06ff]", "", (text or "").casefold())
    heard, target = clean(transcript), clean(expected)
    if not heard or len(heard) < 2:
        return {"status": "repeat", "similarity": 0.0}
    ratio = difflib.SequenceMatcher(None, heard, target).ratio()
    status = "review" if ratio >= 0.55 else "retry"
    return {"status": status, "similarity": ratio}
