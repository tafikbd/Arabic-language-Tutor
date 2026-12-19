import json
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

from services.spaced_repetition import ReviewState, schedule_review


class TutorDatabase:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(self.path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self, lessons: list[dict]) -> None:
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS user_settings (
                    user_id INTEGER PRIMARY KEY, daily_word_target INTEGER NOT NULL DEFAULT 15,
                    study_minutes INTEGER NOT NULL DEFAULT 45, timezone TEXT NOT NULL DEFAULT 'Asia/Dhaka',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS lessons (
                    day INTEGER PRIMARY KEY, module TEXT NOT NULL, title TEXT NOT NULL,
                    content_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lesson_progress (
                    user_id INTEGER NOT NULL, lesson_day INTEGER NOT NULL REFERENCES lessons(day),
                    current_step INTEGER NOT NULL DEFAULT 0, completed INTEGER NOT NULL DEFAULT 0,
                    score REAL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, lesson_day)
                );
                CREATE TABLE IF NOT EXISTS vocabulary (
                    id INTEGER PRIMARY KEY, lesson_day INTEGER NOT NULL REFERENCES lessons(day),
                    arabic TEXT NOT NULL, pronunciation_bn TEXT NOT NULL, meaning_bn TEXT NOT NULL,
                    meaning_en TEXT NOT NULL, language_type TEXT NOT NULL, category TEXT NOT NULL,
                    example_ar TEXT NOT NULL, example_pronunciation_bn TEXT NOT NULL,
                    example_bn TEXT NOT NULL, context_bn TEXT NOT NULL, alternatives_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_vocabulary_day ON vocabulary(lesson_day);
                CREATE UNIQUE INDEX IF NOT EXISTS idx_vocabulary_unique
                    ON vocabulary(lesson_day, arabic);
                CREATE TABLE IF NOT EXISTS vocabulary_progress (
                    user_id INTEGER NOT NULL, vocabulary_id INTEGER NOT NULL REFERENCES vocabulary(id),
                    repetitions INTEGER NOT NULL DEFAULT 0, ease_factor REAL NOT NULL DEFAULT 2.5,
                    interval_days INTEGER NOT NULL DEFAULT 0, last_review TEXT, next_due TEXT,
                    correct_count INTEGER NOT NULL DEFAULT 0, incorrect_count INTEGER NOT NULL DEFAULT 0,
                    mastered INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (user_id, vocabulary_id)
                );
                CREATE INDEX IF NOT EXISTS idx_vocabulary_due
                    ON vocabulary_progress(user_id, next_due, incorrect_count);
                CREATE TABLE IF NOT EXISTS quiz_attempts (
                    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, vocabulary_id INTEGER,
                    mode TEXT NOT NULL, answer TEXT NOT NULL, correct INTEGER,
                    attempted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_quiz_user ON quiz_attempts(user_id, attempted_at);
                CREATE TABLE IF NOT EXISTS quiz_questions (
                    id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, vocabulary_id INTEGER NOT NULL,
                    mode TEXT NOT NULL, expected TEXT NOT NULL, options_json TEXT NOT NULL,
                    explanation TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS grammar_topics (
                    id INTEGER PRIMARY KEY, lesson_day INTEGER NOT NULL UNIQUE REFERENCES lessons(day),
                    title TEXT NOT NULL, explanation TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS mistake_history (
                    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, vocabulary_id INTEGER,
                    category TEXT NOT NULL, expected TEXT NOT NULL, given TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_mistakes_user ON mistake_history(user_id, created_at);
                CREATE TABLE IF NOT EXISTS conversation_history (
                    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, scenario TEXT NOT NULL,
                    role TEXT NOT NULL, content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS daily_reports (
                    user_id INTEGER NOT NULL, report_date TEXT NOT NULL, lesson_day INTEGER,
                    vocabulary_correct INTEGER NOT NULL DEFAULT 0,
                    vocabulary_total INTEGER NOT NULL DEFAULT 0,
                    grammar_score REAL, speaking_practice INTEGER NOT NULL DEFAULT 0,
                    reading_score REAL, writing_score REAL,
                    PRIMARY KEY (user_id, report_date)
                );
                CREATE TABLE IF NOT EXISTS audio_cache (
                    cache_key TEXT PRIMARY KEY, file_path TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS user_state (
                    user_id INTEGER NOT NULL, state_key TEXT NOT NULL, value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, state_key)
                );
                PRAGMA user_version=1;
            """)
            for lesson in lessons:
                db.execute(
                    "INSERT OR IGNORE INTO lessons(day,module,title,content_json) VALUES(?,?,?,?)",
                    (lesson["day"], lesson["module"], lesson["title"],
                     json.dumps(lesson, ensure_ascii=False)),
                )
                db.execute(
                    "INSERT OR IGNORE INTO grammar_topics(lesson_day,title,explanation) VALUES(?,?,?)",
                    (lesson["day"], lesson["title"], lesson["grammar"]),
                )
                for card in lesson["new_vocabulary"]:
                    db.execute("""
                        INSERT OR IGNORE INTO vocabulary(
                            lesson_day,arabic,pronunciation_bn,meaning_bn,meaning_en,
                            language_type,category,example_ar,example_pronunciation_bn,
                            example_bn,context_bn,alternatives_json
                        ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                    """, (
                        lesson["day"], card["arabic"], card["pronunciation_bn"],
                        card["meaning_bn"], card["meaning_en"], card["language_type"],
                        card["category"], card["example_ar"], card["example_pronunciation_bn"],
                        card["example_bn"], card["context_bn"],
                        json.dumps(card["alternatives"], ensure_ascii=False),
                    ))

    def ensure_user(self, user_id: int, word_target: int, minutes: int, timezone: str) -> None:
        with self.connect() as db:
            db.execute("""
                INSERT INTO user_settings(user_id,daily_word_target,study_minutes,timezone)
                VALUES(?,?,?,?) ON CONFLICT(user_id) DO NOTHING
            """, (user_id, word_target, minutes, timezone))

    def settings(self, user_id: int) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
            return dict(row) if row else {}

    def update_setting(self, user_id: int, field: str, value: int) -> None:
        allowed = {"daily_word_target": (1, 50), "study_minutes": (10, 180)}
        if field not in allowed or not allowed[field][0] <= value <= allowed[field][1]:
            raise ValueError("Invalid setting.")
        with self.connect() as db:
            db.execute(f"UPDATE user_settings SET {field}=? WHERE user_id=?", (value, user_id))

    def lesson(self, day: int) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT content_json FROM lessons WHERE day=?", (day,)).fetchone()
            return json.loads(row["content_json"]) if row else None

    def lesson_count(self) -> int:
        with self.connect() as db:
            return int(db.execute("SELECT COUNT(*) FROM lessons").fetchone()[0])

    def lesson_progress(self, user_id: int, day: int) -> dict:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM lesson_progress WHERE user_id=? AND lesson_day=?",
                (user_id, day),
            ).fetchone()
            return dict(row) if row else {"current_step": 0, "completed": 0, "score": None}

    def advance_lesson(self, user_id: int, day: int, step: int, completed: bool = False) -> None:
        with self.connect() as db:
            db.execute("""
                INSERT INTO lesson_progress(user_id,lesson_day,current_step,completed)
                VALUES(?,?,?,?) ON CONFLICT(user_id,lesson_day) DO UPDATE SET
                current_step=excluded.current_step, completed=excluded.completed,
                updated_at=CURRENT_TIMESTAMP
            """, (user_id, day, step, int(completed)))

    def current_day(self, user_id: int) -> int:
        with self.connect() as db:
            row = db.execute(
                "SELECT MIN(day) FROM lessons WHERE day NOT IN "
                "(SELECT lesson_day FROM lesson_progress WHERE user_id=? AND completed=1)",
                (user_id,),
            ).fetchone()
            return int(row[0] or 46)

    def vocabulary_for_user(self, user_id: int, lesson_day: int | None = None, limit: int = 100) -> list[dict]:
        with self.connect() as db:
            if lesson_day is None:
                rows = db.execute("""
                    SELECT v.*, COALESCE(p.incorrect_count,0) incorrect_count
                    FROM vocabulary v LEFT JOIN vocabulary_progress p
                      ON p.vocabulary_id=v.id AND p.user_id=?
                    WHERE v.lesson_day <= (SELECT COALESCE(MIN(day),45) FROM lessons
                      WHERE day NOT IN (SELECT lesson_day FROM lesson_progress
                       WHERE user_id=? AND completed=1))
                    ORDER BY v.lesson_day,v.id LIMIT ?
                """, (user_id, user_id, limit)).fetchall()
            else:
                rows = db.execute("SELECT * FROM vocabulary WHERE lesson_day=? LIMIT ?",
                                  (lesson_day, limit)).fetchall()
        return [self._card(row) for row in rows]

    def due_vocabulary(self, user_id: int, today: date | None = None, limit: int = 20) -> list[dict]:
        today = (today or date.today()).isoformat()
        with self.connect() as db:
            rows = db.execute("""
                SELECT v.*, COALESCE(p.incorrect_count,0) incorrect_count,
                       COALESCE(p.repetitions,0) repetitions
                FROM vocabulary v JOIN vocabulary_progress p ON p.vocabulary_id=v.id
                WHERE p.user_id=? AND (p.next_due IS NULL OR p.next_due<=?)
                ORDER BY p.incorrect_count DESC, p.next_due, v.lesson_day LIMIT ?
            """, (user_id, today, limit)).fetchall()
        return [self._card(row) for row in rows]

    @staticmethod
    def _card(row: sqlite3.Row) -> dict:
        card = dict(row)
        card["alternatives"] = json.loads(card.pop("alternatives_json", "[]"))
        return card

    def record_answer(self, user_id: int, card_id: int, mode: str, answer: str,
                      correct: bool, today: date | None = None) -> None:
        today = today or date.today()
        rating = "good" if correct else "again"
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM vocabulary_progress WHERE user_id=? AND vocabulary_id=?",
                (user_id, card_id),
            ).fetchone()
            old = ReviewState(
                repetitions=row["repetitions"] if row else 0,
                ease_factor=row["ease_factor"] if row else 2.5,
                interval_days=row["interval_days"] if row else 0,
            )
            updated, due = schedule_review(old, rating, today)
            db.execute("""
                INSERT INTO vocabulary_progress(
                    user_id,vocabulary_id,repetitions,ease_factor,interval_days,last_review,
                    next_due,correct_count,incorrect_count,mastered
                ) VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(user_id,vocabulary_id) DO UPDATE SET
                repetitions=excluded.repetitions,ease_factor=excluded.ease_factor,
                interval_days=excluded.interval_days,last_review=excluded.last_review,
                next_due=excluded.next_due,correct_count=excluded.correct_count,
                incorrect_count=excluded.incorrect_count,mastered=excluded.mastered
            """, (
                user_id, card_id, updated.repetitions, updated.ease_factor,
                updated.interval_days, today.isoformat(), due.isoformat(),
                (row["correct_count"] if row else 0) + int(correct),
                (row["incorrect_count"] if row else 0) + int(not correct),
                int(updated.repetitions >= 3),
            ))
            db.execute(
                "INSERT INTO quiz_attempts(user_id,vocabulary_id,mode,answer,correct) VALUES(?,?,?,?,?)",
                (user_id, card_id, mode, answer, int(correct)),
            )
            if not correct:
                expected_row = db.execute("SELECT arabic FROM vocabulary WHERE id=?", (card_id,)).fetchone()
                db.execute("""
                    INSERT INTO mistake_history(user_id,vocabulary_id,category,expected,given)
                    VALUES(?,?,?,?,?)
                """, (user_id, card_id, "vocabulary", expected_row["arabic"], answer))
            db.execute("""
                INSERT INTO daily_reports(user_id,report_date,vocabulary_correct,vocabulary_total)
                VALUES(?,?,?,1) ON CONFLICT(user_id,report_date) DO UPDATE SET
                vocabulary_correct=vocabulary_correct+excluded.vocabulary_correct,
                vocabulary_total=vocabulary_total+1
            """, (user_id, today.isoformat(), int(correct)))

    def review_state(self, user_id: int, card_id: int) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT repetitions,ease_factor,interval_days FROM vocabulary_progress "
                "WHERE user_id=? AND vocabulary_id=?", (user_id, card_id)
            ).fetchone()
        return dict(row) if row else None

    def apply_review_rating(self, user_id: int, card_id: int, before: dict,
                            rating: str, today: date) -> None:
        previous = ReviewState(
            before["repetitions"], before["ease_factor"], before["interval_days"]
        )
        updated, due = schedule_review(previous, rating, today)
        with self.connect() as db:
            db.execute("""
                UPDATE vocabulary_progress SET repetitions=?,ease_factor=?,interval_days=?,
                    last_review=?,next_due=?,mastered=?
                WHERE user_id=? AND vocabulary_id=?
            """, (
                updated.repetitions, updated.ease_factor, updated.interval_days,
                today.isoformat(), due.isoformat(), int(updated.repetitions >= 3),
                user_id, card_id,
            ))

    def save_question(self, question_id: str, user_id: int, card_id: int, mode: str,
                      expected: str, options: list[str], explanation: str) -> None:
        with self.connect() as db:
            db.execute("""
                INSERT OR REPLACE INTO quiz_questions(id,user_id,vocabulary_id,mode,expected,options_json,explanation)
                VALUES(?,?,?,?,?,?,?)
            """, (question_id, user_id, card_id, mode, expected,
                  json.dumps(options, ensure_ascii=False), explanation))

    def question(self, question_id: str, user_id: int) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM quiz_questions WHERE id=? AND user_id=?", (question_id, user_id)
            ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["options"] = json.loads(item.pop("options_json"))
        return item

    def delete_question(self, question_id: str, user_id: int) -> None:
        with self.connect() as db:
            db.execute("DELETE FROM quiz_questions WHERE id=? AND user_id=?", (question_id, user_id))

    def progress(self, user_id: int, today: date | None = None) -> dict:
        today = today or date.today()
        with self.connect() as db:
            result = {
                "lessons_completed": db.execute(
                    "SELECT COUNT(*) FROM lesson_progress WHERE user_id=? AND completed=1",
                    (user_id,),
                ).fetchone()[0],
                "vocabulary_seen": db.execute(
                    "SELECT COUNT(*) FROM vocabulary_progress WHERE user_id=? AND correct_count+incorrect_count>0",
                    (user_id,),
                ).fetchone()[0],
                "vocabulary_mastered": db.execute(
                    "SELECT COUNT(*) FROM vocabulary_progress WHERE user_id=? AND mastered=1",
                    (user_id,),
                ).fetchone()[0],
                "due": db.execute(
                    "SELECT COUNT(*) FROM vocabulary_progress WHERE user_id=? AND next_due<=?",
                    (user_id, today.isoformat()),
                ).fetchone()[0],
                "quiz_correct": db.execute(
                    "SELECT COALESCE(SUM(correct),0) FROM quiz_attempts WHERE user_id=?",
                    (user_id,),
                ).fetchone()[0],
                "quiz_total": db.execute(
                    "SELECT COUNT(*) FROM quiz_attempts WHERE user_id=? AND correct IS NOT NULL",
                    (user_id,)
                ).fetchone()[0],
            }
            study_days = {
                row[0] for row in db.execute(
                    "SELECT report_date FROM daily_reports WHERE user_id=? ORDER BY report_date DESC",
                    (user_id,),
                ).fetchall()
            }
        anchor = today if today.isoformat() in study_days else today - timedelta(days=1)
        streak = 0
        while anchor.isoformat() in study_days:
            streak += 1
            anchor -= timedelta(days=1)
        result["streak"] = streak
        return result

    def record_text_attempt(self, user_id: int, mode: str, answer: str,
                            today: date | None = None) -> None:
        with self.connect() as db:
            db.execute(
                "INSERT INTO quiz_attempts(user_id,mode,answer,correct) VALUES(?,?,?,NULL)",
                (user_id, mode, answer),
            )
            db.execute("""
                INSERT INTO daily_reports(user_id,report_date) VALUES(?,?)
                ON CONFLICT(user_id,report_date) DO NOTHING
            """, (user_id, (today or date.today()).isoformat()))

    def mark_lesson_activity(self, user_id: int, lesson_day: int, today: date | None = None) -> None:
        with self.connect() as db:
            db.execute("""
                INSERT INTO daily_reports(user_id,report_date,lesson_day) VALUES(?,?,?)
                ON CONFLICT(user_id,report_date) DO UPDATE SET lesson_day=excluded.lesson_day
            """, (user_id, (today or date.today()).isoformat(), lesson_day))

    def save_state(self, user_id: int, key: str, value: dict | None) -> None:
        with self.connect() as db:
            if value is None:
                db.execute("DELETE FROM user_state WHERE user_id=? AND state_key=?", (user_id, key))
            else:
                db.execute("""
                    INSERT INTO user_state(user_id,state_key,value_json) VALUES(?,?,?)
                    ON CONFLICT(user_id,state_key) DO UPDATE SET
                    value_json=excluded.value_json,updated_at=CURRENT_TIMESTAMP
                """, (user_id, key, json.dumps(value, ensure_ascii=False)))

    def get_state(self, user_id: int, key: str) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT value_json FROM user_state WHERE user_id=? AND state_key=?", (user_id, key)
            ).fetchone()
        return json.loads(row["value_json"]) if row else None

    def save_conversation(self, user_id: int, scenario: str, role: str, content: str) -> None:
        with self.connect() as db:
            db.execute("""
                INSERT INTO conversation_history(user_id,scenario,role,content) VALUES(?,?,?,?)
            """, (user_id, scenario, role, content))

    def conversation(self, user_id: int, scenario: str, limit: int = 8) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("""
                SELECT role,content FROM conversation_history
                WHERE user_id=? AND scenario=? ORDER BY id DESC LIMIT ?
            """, (user_id, scenario, limit)).fetchall()
        return [dict(row) for row in reversed(rows)]

    def add_speaking_practice(self, user_id: int, today: date | None = None) -> None:
        with self.connect() as db:
            db.execute("""
                INSERT INTO daily_reports(user_id,report_date,speaking_practice) VALUES(?,?,1)
                ON CONFLICT(user_id,report_date) DO UPDATE SET speaking_practice=speaking_practice+1
            """, (user_id, (today or date.today()).isoformat()))

    def daily_report(self, user_id: int, report_date: date | None = None) -> dict:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM daily_reports WHERE user_id=? AND report_date=?",
                (user_id, (report_date or date.today()).isoformat()),
            ).fetchone()
        return dict(row) if row else {
            "vocabulary_correct": 0, "vocabulary_total": 0, "speaking_practice": 0,
            "grammar_score": None, "reading_score": None, "writing_score": None,
        }

    def backup(self, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(self.path)) as source, sqlite3.connect(str(target)) as destination:
            source.backup(destination)

    def restore(self, source_path: Path) -> None:
        with sqlite3.connect(str(source_path)) as source:
            check = source.execute("PRAGMA quick_check").fetchone()
            if not check or check[0] != "ok":
                raise ValueError("Backup file failed SQLite integrity check.")
            version = source.execute("PRAGMA user_version").fetchone()[0]
            if version != 1:
                raise ValueError("Backup has an unsupported database schema version.")
            tables = {row[0] for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
            if not {"user_settings", "lessons", "vocabulary", "lesson_progress"} <= tables:
                raise ValueError("Backup does not contain a tutor database.")
            with sqlite3.connect(str(self.path)) as destination:
                source.backup(destination)
