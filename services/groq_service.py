import asyncio


class GroqTutor:
    def __init__(self, api_key: str, model: str, timeout: float = 25.0):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def ask(self, prompt: str, history: list[dict] | None = None) -> str:
        if not self.api_key:
            raise RuntimeError("GROQ_API_KEY is not configured.")
        return await asyncio.wait_for(asyncio.to_thread(self._ask_sync, prompt, history or []), self.timeout)

    def _ask_sync(self, prompt: str, history: list[dict]) -> str:
        try:
            from groq import Groq
        except ImportError as exc:
            raise RuntimeError("Install the groq package to use AI tutoring.") from exc
        client = Groq(api_key=self.api_key, timeout=self.timeout, max_retries=2)
        messages = [{
            "role": "system",
            "content": (
                "You are a careful beginner Arabic tutor for a Bengali-speaking learner preparing "
                "for life and work in Qatar. Explain in simple Bengali. Prioritize verified spoken "
                "Gulf/Qatari Arabic; label every dialect phrase as Gulf/Qatari or Fusha. Do not "
                "invent regional claims. Correct the learner kindly, show Arabic, Bengali meaning, "
                "and word-by-word sentence structure. Keep responses concise."
            ),
        }]
        messages.extend(history[-8:])
        messages.append({"role": "user", "content": prompt})
        try:
            result = client.chat.completions.create(
                model=self.model, messages=messages, temperature=0.25, max_tokens=500
            )
        except Exception as exc:
            raise RuntimeError(f"Groq tutoring request failed: {exc}") from exc
        content = result.choices[0].message.content
        if not content:
            raise RuntimeError("Groq returned an empty tutoring response.")
        return content.strip()


class GroqSpeechToText:
    def __init__(self, api_key: str, model: str, timeout: float = 40.0):
        self.api_key, self.model, self.timeout = api_key, model, timeout

    async def transcribe(self, filename: str, audio: bytes) -> tuple[str, float | None]:
        if not self.api_key:
            raise RuntimeError("GROQ_API_KEY is not configured.")
        return await asyncio.wait_for(
            asyncio.to_thread(self._transcribe_sync, filename, audio), self.timeout
        )

    def _transcribe_sync(self, filename: str, audio: bytes) -> tuple[str, float | None]:
        try:
            from groq import Groq
        except ImportError as exc:
            raise RuntimeError("Install the groq package for speech transcription.") from exc
        client = Groq(api_key=self.api_key, timeout=self.timeout, max_retries=2)
        try:
            result = client.audio.transcriptions.create(
                file=(filename, audio), model=self.model, language="ar", response_format="verbose_json"
            )
        except Exception as exc:
            raise RuntimeError(f"Speech transcription failed: {exc}") from exc
        confidence = None
        if getattr(result, "segments", None):
            scores = [getattr(segment, "avg_logprob", None) for segment in result.segments]
            scores = [score for score in scores if score is not None]
            if scores:
                confidence = sum(scores) / len(scores)
        return (getattr(result, "text", "") or "").strip(), confidence
