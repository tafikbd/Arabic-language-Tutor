# Personal Qatar Arabic AI Tutor

A private Telegram tutor for one Bengali-speaking learner preparing for everyday and workplace communication in Qatar. It prioritizes practical spoken Gulf/Qatari Arabic, labels Gulf/Qatari Arabic separately from Fusha, and does not promise fluency in 45 days.

## Features

- Sequential 45-day curriculum with objectives, vocabulary, expressions, sentence structure, grammar, listening, speaking, reading, writing, quizzes, revision, and homework on every day.
- Bengali explanations and Bengali pronunciations; current curriculum contains 180 seeded vocabulary cards (four per lesson).
- Persistent lesson-step position, quiz attempts, mistakes, vocabulary review scheduling, daily reports, streak, and progress in SQLite.
- SM-2-style Again/Hard/Good/Easy scheduling. Quiz failures are due again the following day; viewing a card does not count as mastery.
- Twelve selectable quiz modes, including Arabic/Bengali recall, pronunciation, sentence construction, missing word, listening, real-life context, and Gulf/Fusha identification.
- Optional Groq text tutoring and Arabic speech transcription; stored lessons and quizzes work without Groq.
- Optional Arabic TTS (`gtts`), optional FFmpeg OGG conversion, practical roleplay scenarios, and downloadable SQLite backup/restore.
- Private single-user authorization through `ALLOWED_USER_ID`.

The initial syllabus provides four curated new words per lesson, or 180 seeded cards in total. The adjustable word-target setting is stored, but the seed data does not yet supply 15–25 distinct curated new words for every day. Reaching that target consistently requires extending `data/curriculum.json` with more cards. ASR text comparison is not pronunciation scoring. Gulf wording and transliteration can vary by speaker and region; verify unfamiliar phrases with a trusted local speaker before relying on them.

## Requirements

- Python 3.11 or newer.
- Telegram bot token and the authorized learner's numeric Telegram user ID.
- Groq API key is optional for stored lessons/quizzes, and required for AI tutoring and voice transcription.
- FFmpeg is optional; Telegram OGG audio is sent directly to the configured speech provider when FFmpeg is not installed.

## Install and run locally

1. Create a Telegram bot with [@BotFather](https://t.me/BotFather) and obtain the private learner's numeric Telegram user ID.
2. Obtain a Groq API key at [console.groq.com](https://console.groq.com/) if AI or speech recognition is wanted.
3. Create and activate a virtual environment, then install dependencies:

   ```sh
   python3.11 -m venv .venv
   . .venv/bin/activate
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set at least `BOT_TOKEN` and `ALLOWED_USER_ID`. Keep `.env` private; it is ignored by Git.
5. Start the bot:

   ```sh
   python bot.py
   ```

The bot starts Telegram long polling and a lightweight `GET /health` endpoint on `PORT` (default 8080). SQLite tables and lesson content are initialized automatically. `/start` opens the Bengali menu; `/today` resumes the last saved lesson step.

## Environment variables

| Variable | Required | Default | Purpose |
|---|---:|---|---|
| `BOT_TOKEN` | Yes | — | Telegram Bot API token |
| `ALLOWED_USER_ID` | Yes | — | The only permitted Telegram numeric user ID; group chats are not allowed |
| `GROQ_API_KEY` | No | empty | Enables Groq AI tutor and speech transcription |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Chat model; change to a model available to your Groq account |
| `WHISPER_MODEL` | No | `whisper-large-v3-turbo` | Groq transcription model; change if unavailable to your account |
| `TIMEZONE` | No | `Asia/Dhaka` | Timezone used for daily progress and due dates |
| `DATABASE_PATH` | No | `data/tutor.sqlite3` | SQLite database location |
| `TTS_PROVIDER` | No | `none` | `none` or `gtts`; gTTS requires outbound network access |
| `DAILY_WORD_TARGET` | No | `15` | Initial adjustable word-target setting (1–50) |
| `PORT` | No | `8080` | Health-check listener port |

Groq model availability and quotas can change and depend on the account. Confirm model access in the Groq console before deployment. `whisper-large-v3-turbo` is the default transcription model, and the model name is configurable. This runtime could not reach Groq's live documentation to re-check current availability.

## Telegram commands

`/start`, `/today`, `/vocabulary`, `/quiz`, `/revision`, `/grammar`, `/speak`, `/roleplay`, `/progress`, `/backup`, `/restore`, `/settings`, `/tutor`, `/help`.

Quizzes accept one answer per question and record correct and incorrect answers. Incorrect vocabulary is scheduled for review. Each lesson step is stored, so restarting the process does not lose the lesson position. `/backup` sends a SQLite snapshot; `/restore` accepts a previous `.sqlite3` backup from the authorized private user and verifies its integrity/schema before restoring.

## Render deployment

1. Push this repository to GitHub and create a Render **Web Service** from it.
2. Set the build command to `pip install -r requirements.txt` and the start command to `python bot.py`.
3. Add `BOT_TOKEN`, `ALLOWED_USER_ID`, and any desired Groq/TTS settings under Render environment variables. Do not commit credentials.
4. Choose an always-on instance with persistent disk storage for reliable 45-day use. Mount a disk (for example at `/var/data`) and set `DATABASE_PATH=/var/data/tutor.sqlite3`.
5. Deploy and confirm the service's `/health` endpoint returns `ok`; then send `/start` to the bot.

Render's free web instances can sleep and have ephemeral filesystems; a restart or redeploy can lose the SQLite database. Free-tier sleep may interrupt polling, and persistent disks/always-on execution may require a paid plan. Back up regularly even when using persistent storage. Do not use a free ephemeral instance for a course where progress must survive restarts.

## Curriculum and tests

Curriculum and roleplay content live in `data/curriculum.json` and `data/scenarios.json`, not in the bot entry point. The curriculum loader checks that days 1–45 are sequential and that every required lesson section is populated.

Install `requirements.txt`, then run the unit suite without Telegram/Groq credentials or API calls:

```sh
python -m unittest discover -s tests -v
```

The bot-registration test uses the installed Telegram library; the suite does not contact Telegram or Groq.
