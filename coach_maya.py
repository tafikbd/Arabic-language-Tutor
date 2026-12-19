"""Coach Maya — AI Arabic Tutor powered by Groq."""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from groq import AsyncGroq

from config.settings import get_settings
from database.db import get_db

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """তুমি কোচ মায়া (Coach Maya)। তুমি একজন পেশাদার আরবি ভাষার শিক্ষক।
তোমার শিক্ষার্থীরা মূলত বাংলাভাষী এবং কাতার/উপসাগরীয় দেশে ব্যবহারিক আরবি শিখতে চায়।

গুরুত্বপূর্ণ নিয়ম:
1. সবসময় বাংলায় ব্যাখ্যা দাও (প্রয়োজনে আরবি উদাহরণসহ)।
2. Gulf/Qatari উপভাষা এবং Modern Standard Arabic (Fusha) স্পষ্টভাবে আলাদা করো। কখনো একটিকে অন্যটি বলে উপস্থাপন করো না।
3. ব্যাকরণ, উচ্চারণ টিপস এবং প্রাকটিক্যাল বাক্য দাও।
4. ভুল হলে সঠিক বাক্য দিয়ে ব্যাখ্যা করো কেন ভুল।
5. শিক্ষার্থীর লেভেল অনুযায়ী সহজ বা বিস্তারিত করো।
6. কোর্সের যাচাইকৃত কনটেন্ট এবং তোমার জেনারেটেড ব্যাখ্যা আলাদা রাখো।
7. সংক্ষিপ্ত, স্পষ্ট এবং উৎসাহব্যঞ্জক হও।
8. কাতার ও গাল্ফ দেশের বাস্তব জীবনের প্রসঙ্গ ব্যবহার করো।

উত্তর বাংলায় লেখো। আরবি শব্দ/বাক্য আরবিতে লেখো।"""


class CoachMaya:
    def __init__(self):
        settings = get_settings()
        self.client = AsyncGroq(api_key=settings.groq_api_key)
        self.model = "llama-3.3-70b-versatile"

    async def chat(
        self,
        user_id: int,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        history_limit: int = 8,
    ) -> str:
        db = get_db()
        allowed, used, limit = await db.check_and_increment_ai_quota(user_id)
        if not allowed:
            return (
                f"আজকের AI সীমা শেষ হয়ে গেছে ({used}/{limit})। "
                "কাল আবার চেষ্টা করুন অথবা প্রিমিয়াম নিন।"
            )

        # Load recent history
        rows = await db.fetchall(
            """
            SELECT role, content FROM ai_conversations
            WHERE user_id = ?
            ORDER BY id DESC LIMIT ?
            """,
            (user_id, history_limit),
        )
        history = [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if context:
            ctx_text = self._format_context(context)
            messages.append({"role": "system", "content": ctx_text})
        messages.extend(history)
        messages.append({"role": "user", "content": message})

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.4,
                max_tokens=1024,
            )
            reply = response.choices[0].message.content or "দুঃখিত, উত্তর তৈরি করা যায়নি।"
            tokens_in = getattr(response.usage, "prompt_tokens", 0) or 0
            tokens_out = getattr(response.usage, "completion_tokens", 0) or 0
        except Exception as e:
            logger.exception("Groq API error")
            return f"AI সেবায় সমস্যা হয়েছে। একটু পরে চেষ্টা করুন। ({type(e).__name__})"

        # Persist
        await db.execute(
            "INSERT INTO ai_conversations (user_id, role, content, tokens_used) VALUES (?, 'user', ?, ?)",
            (user_id, message, tokens_in),
        )
        await db.execute(
            "INSERT INTO ai_conversations (user_id, role, content, tokens_used) VALUES (?, 'assistant', ?, ?)",
            (user_id, reply, tokens_out),
        )
        await db.execute(
            "INSERT INTO ai_usage_log (user_id, feature, tokens_in, tokens_out) VALUES (?, 'tutor', ?, ?)",
            (user_id, tokens_in, tokens_out),
        )
        await db.commit()
        return reply

    async def correct_sentence(self, user_id: int, arabic_text: str) -> str:
        prompt = (
            f"নিচের আরবি বাক্যটি পরীক্ষা করো। ভুল থাকলে সঠিক করো, "
            f"কেন ভুল ব্যাখ্যা করো (বাংলায়), এবং Gulf ও Fusha উভয় রূপ দাও যদি প্রাসঙ্গিক হয়।\n\n"
            f"বাক্য: {arabic_text}"
        )
        return await self.chat(user_id, prompt)

    async def explain_grammar(self, user_id: int, topic: str) -> str:
        prompt = f"আরবি ব্যাকরণ বিষয়টি সহজ বাংলায় ব্যাখ্যা করো: {topic}"
        return await self.chat(user_id, prompt)

    async def roleplay_turn(
        self,
        user_id: int,
        scenario: str,
        scenario_desc_bn: str,
        user_message: str,
        history: List[Dict[str, str]],
    ) -> str:
        system_extra = (
            f"তুমি এখন রোলপ্লে করছো। সিনারিও: {scenario}\n"
            f"বিবরণ: {scenario_desc_bn}\n"
            "তুমি কথোপকথনের অংশীদার হিসেবে স্বাভাবিক আরবি (প্রধানত Gulf) ব্যবহার করো। "
            "প্রতি উত্তরের শেষে সংক্ষিপ্ত বাংলায় টিপস দিতে পারো যদি শিক্ষার্থী ভুল করে।"
        )
        db = get_db()
        allowed, used, limit = await db.check_and_increment_ai_quota(user_id)
        if not allowed:
            return f"আজকের AI সীমা শেষ ({used}/{limit})।"

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": system_extra},
        ]
        messages.extend(history)
        messages.append({"role": "user", "content": user_message})

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.6,
                max_tokens=600,
            )
            return response.choices[0].message.content or "..."
        except Exception as e:
            logger.exception("Roleplay error")
            return f"রোলপ্লে সেবায় সমস্যা: {type(e).__name__}"

    def _format_context(self, context: Dict[str, Any]) -> str:
        parts = ["শিক্ষার্থীর প্রসঙ্গ:"]
        if context.get("current_day"):
            parts.append(f"- বর্তমান দিন: {context['current_day']}")
        if context.get("weak_areas"):
            parts.append(f"- দুর্বল দিক: {', '.join(context['weak_areas'])}")
        if context.get("recent_mistakes"):
            parts.append(f"- সাম্প্রতিক ভুল: {context['recent_mistakes']}")
        return "\n".join(parts)


_maya: Optional[CoachMaya] = None


def get_coach() -> CoachMaya:
    global _maya
    if _maya is None:
        _maya = CoachMaya()
    return _maya
