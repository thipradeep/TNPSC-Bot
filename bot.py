#!/usr/bin/env python3
"""
TNPSC Group 4 Preparation Telegram Bot (PollQuiz-Only • Multi-Subject Edition)
=============================================================================
- Reads TELEGRAM_BOT_TOKEN safely from environment variable or .env file (GitHub-safe)
- Loads full multi-subject PYQ bank (Tamil, English, General Studies, Aptitude) from questions.json
- Native Telegram Quiz Polls ONLY (Checkbox button mode removed)
- Automatic Schedule: Sends 5 Quiz Polls every 10 minutes (4 batches = 20 questions/day)
- Instant Feedback: Shows ✅ Correct / ❌ Wrong in Poll + sends full Reason message when you vote
"""

import asyncio
import json
import logging
import os
import random
from pathlib import Path
from telegram import Poll, Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    PollAnswerHandler,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)


def load_env_file() -> None:
    """Loads key=value pairs from .env if present (no external dependency required)."""
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


load_env_file()
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()

QUESTIONS_FILE = Path(__file__).parent / "questions.json"
if not QUESTIONS_FILE.exists():
    raise FileNotFoundError(
        f"questions.json not found at {QUESTIONS_FILE}. Ensure questions.json is in the same folder as bot.py."
    )

with open(QUESTIONS_FILE, "r", encoding="utf-8") as _f:
    ALL_QUESTIONS = json.load(_f)

OPTION_LABELS = ["A", "B", "C", "D"]
BATCH_SIZE = 5
TIME_GAP_SECONDS = 600  # 10 minutes (600 seconds)
DAILY_TOTAL_QUESTIONS = 20

SUBSCRIBERS_FILE = Path(__file__).parent / "subscribers.json"

SUBJECT_ALIASES = {
    "tamil": "Tamil",
    "eng": "English",
    "english": "English",
    "gs": "General Studies",
    "gk": "General Studies",
    "general": "General Studies",
    "apt": "Aptitude",
    "aptitude": "Aptitude",
    "maths": "Aptitude",
}


def load_subscribers() -> set[int]:
    if SUBSCRIBERS_FILE.exists():
        try:
            return set(json.loads(SUBSCRIBERS_FILE.read_text(encoding="utf-8")))
        except Exception:
            return set()
    return set()


def save_subscriber(chat_id: int) -> None:
    subs = load_subscribers()
    subs.add(chat_id)
    SUBSCRIBERS_FILE.write_text(json.dumps(list(subs)), encoding="utf-8")


def get_session(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> dict:
    sessions = context.bot_data.setdefault("sessions", {})
    if chat_id not in sessions:
        sessions[chat_id] = {
            "score": 0,
            "answered_count": 0,
            "history": {},
            "asked_ids": set(),
            "daily_sent_count": 0,
        }
    return sessions[chat_id]


async def send_poll_batch(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    count: int = BATCH_SIZE,
    year_filter: str | None = None,
    subject_filter: str | None = None,
    batch_label: str = "",
) -> None:
    """Sends a batch of 5 native Telegram Quiz Polls and registers each poll ID for detailed feedback."""
    session = get_session(context, chat_id)
    pool = ALL_QUESTIONS
    if year_filter:
        filtered = [q for q in pool if q["year"] == year_filter]
        if filtered:
            pool = filtered
    if subject_filter:
        filtered = [q for q in pool if q.get("subject", "").lower() == subject_filter.lower()]
        if filtered:
            pool = filtered

    asked_ids = session.get("asked_ids", set())
    available = [q for q in pool if q["id"] not in asked_ids]
    if len(available) < count:
        asked_ids.clear()
        available = list(pool)

    selected_questions = random.sample(available, min(count, len(available)))
    for q in selected_questions:
        asked_ids.add(q["id"])

    header_title = (
        f"📋 *TNPSC Group 4 PollQuiz ({batch_label})*"
        if batch_label
        else f"📋 *TNPSC Group 4 PollQuiz ({len(selected_questions)} Questions)*"
    )
    await context.bot.send_message(
        chat_id=chat_id,
        text=(
            f"{header_title}\n"
            f"👇 கீழே உள்ள *{len(selected_questions)} Poll வினாக்களுக்கு* விடையளிக்கவும். "
            f"நீங்கள் விடையைத் தொட்டவுடன் சரியா/தவறா என்பதும் முழு விளக்கமும் (Reason) வரும்!"
        ),
        parse_mode="Markdown",
    )

    poll_map = context.bot_data.setdefault("poll_map", {})

    for idx, q in enumerate(selected_questions, start=1):
        correct_idx = q["correct"]
        correct_opt_text = q["options"][correct_idx]
        short_exp = f"✅ விடை: ({OPTION_LABELS[correct_idx]}) {correct_opt_text} | {q['reason']}"
        if len(short_exp) > 198:
            short_exp = short_exp[:195] + "..."

        subj = q.get("subject", "Tamil")
        q_header = f"[Q{idx}/{len(selected_questions)} | {q['year']} {subj}] {q['question']}"
        if len(q_header) > 298:
            q_header = q_header[:295] + "..."

        opts = [
            (f"({OPTION_LABELS[i]}) {opt}"[:98])
            for i, opt in enumerate(q["options"])
        ]

        msg = await context.bot.send_poll(
            chat_id=chat_id,
            question=q_header,
            options=opts,
            type=Poll.QUIZ,
            correct_option_id=correct_idx,
            explanation=short_exp,
            is_anonymous=False,
        )

        poll_map[msg.poll.id] = {
            "chat_id": chat_id,
            "question": q,
            "q_num": idx,
            "batch_size": len(selected_questions),
        }


async def handle_poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Triggered when a user selects an option in any Quiz Poll."""
    poll_answer = update.poll_answer
    poll_id = poll_answer.poll_id
    selected_ids = poll_answer.option_ids

    if not selected_ids:
        return

    chosen_idx = selected_ids[0]
    poll_map = context.bot_data.get("poll_map", {})
    info = poll_map.get(poll_id)
    if not info:
        return

    chat_id = info["chat_id"]
    q = info["question"]
    correct_idx = q["correct"]
    is_correct = chosen_idx == correct_idx

    session = get_session(context, chat_id)
    if is_correct:
        session["score"] += 1
    session["answered_count"] += 1
    session["history"][q["id"]] = is_correct

    subj = q.get("subject", "Tamil")
    if is_correct:
        feedback_text = (
            f"🎉 *சரியான விடை! (CORRECT ANSWER)*  |  `{q['year']} {subj}`\n"
            f"✔️ உங்கள் தேர்வு: *({OPTION_LABELS[chosen_idx]}) {q['options'][chosen_idx]}*\n\n"
            f"💡 *விளக்கம் (Reason for Answer):*\n{q['reason']}"
        )
    else:
        feedback_text = (
            f"❌ *தவறான விடை! (WRONG ANSWER)*  |  `{q['year']} {subj}`\n"
            f"🔸 உங்கள் விடை: *({OPTION_LABELS[chosen_idx]}) {q['options'][chosen_idx]}*\n"
            f"✅ *சரியான விடை:* *({OPTION_LABELS[correct_idx]}) {q['options'][correct_idx]}*\n\n"
            f"💡 *விளக்கம் (Reason for Answer):*\n{q['reason']}"
        )

    await context.bot.send_message(
        chat_id=chat_id, text=feedback_text, parse_mode="Markdown"
    )


async def scheduled_poll_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """JobQueue callback that sends 5 PollQuiz questions every 10 minutes."""
    chat_id = context.job.chat_id
    job_data = context.job.data or {}
    year_filter = job_data.get("year_filter")
    subject_filter = job_data.get("subject_filter")

    session = get_session(context, chat_id)
    current_sent = session.get("daily_sent_count", 0)
    batch_num = (current_sent // BATCH_SIZE) + 1
    total_batches = DAILY_TOTAL_QUESTIONS // BATCH_SIZE

    await send_poll_batch(
        context,
        chat_id=chat_id,
        count=BATCH_SIZE,
        year_filter=year_filter,
        subject_filter=subject_filter,
        batch_label=f"Batch {batch_num}/{total_batches} • {current_sent + 1}–{current_sent + BATCH_SIZE} of {DAILY_TOTAL_QUESTIONS}",
    )

    session["daily_sent_count"] = current_sent + BATCH_SIZE

    if session["daily_sent_count"] >= DAILY_TOTAL_QUESTIONS:
        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                f"🏁 *இன்றைய {DAILY_TOTAL_QUESTIONS} வினாக்கள் (4 Batches x 5 Questions) நிறைவடைந்தன!*\n"
                f"📊 இதுவரை உங்கள் மதிப்பெண்: *{session['score']} / {session['answered_count']}*\n"
                f"⏰ அடுத்த 5 வினாக்கள் 10 நிமிட இடைவெளியில் தொடர்ந்து வரும். நிறுத்த `/stop` அனுப்பவும்."
            ),
            parse_mode="Markdown",
        )
        session["daily_sent_count"] = 0
    else:
        remaining = DAILY_TOTAL_QUESTIONS - session["daily_sent_count"]
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"⏳ அடுத்த *5 Poll வினாக்கள் சரியாக 10 நிமிடங்களில்* தானாக வரும் (இன்றைய இலக்கில் இன்னும் {remaining} வினாக்கள் உள்ளன).",
            parse_mode="Markdown",
        )


async def fallback_loop_runner(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    year_filter: str | None = None,
    subject_filter: str | None = None,
) -> None:
    """Fallback asyncio timer in case JobQueue is not installed."""
    active_loops = context.bot_data.setdefault("active_loops", {})
    while active_loops.get(chat_id, False):
        await asyncio.sleep(TIME_GAP_SECONDS)
        if not active_loops.get(chat_id, False):
            break
        session = get_session(context, chat_id)
        current_sent = session.get("daily_sent_count", 0)
        batch_num = (current_sent // BATCH_SIZE) + 1
        total_batches = DAILY_TOTAL_QUESTIONS // BATCH_SIZE
        await send_poll_batch(
            context,
            chat_id=chat_id,
            count=BATCH_SIZE,
            year_filter=year_filter,
            subject_filter=subject_filter,
            batch_label=f"Batch {batch_num}/{total_batches}",
        )
        session["daily_sent_count"] = (current_sent + BATCH_SIZE) % DAILY_TOTAL_QUESTIONS


def start_repeating_schedule(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    year_filter: str | None = None,
    subject_filter: str | None = None,
) -> None:
    """Starts or resets the 10-minute repeating 5-question PollQuiz schedule."""
    session = get_session(context, chat_id)
    session["daily_sent_count"] = BATCH_SIZE

    if context.job_queue:
        for job in context.job_queue.get_jobs_by_name(f"poll_{chat_id}"):
            job.schedule_removal()
        context.job_queue.run_repeating(
            scheduled_poll_job,
            interval=TIME_GAP_SECONDS,
            first=TIME_GAP_SECONDS,
            chat_id=chat_id,
            name=f"poll_{chat_id}",
            data={"year_filter": year_filter, "subject_filter": subject_filter},
        )
    else:
        active_loops = context.bot_data.setdefault("active_loops", {})
        active_loops[chat_id] = True
        asyncio.create_task(fallback_loop_runner(context, chat_id, year_filter, subject_filter))


def stop_repeating_schedule(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    if context.job_queue:
        for job in context.job_queue.get_jobs_by_name(f"poll_{chat_id}"):
            job.schedule_removal()
    active_loops = context.bot_data.setdefault("active_loops", {})
    active_loops[chat_id] = False


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    save_subscriber(chat_id)

    welcome = (
        "🙏 *வணக்கம்! TNPSC Group 4 PollQuiz Bot-க்கு வரவேற்கிறோம்!*\n\n"
        f"📚 மொத்த வினா வங்கி: *{len(ALL_QUESTIONS)} PYQs (Tamil, English, GS, Aptitude | 2011–2025)*\n"
        "• 📊 *ஒவ்வொரு முறையும் 5 Poll வினாக்கள் (5 Questions per batch)* வரும்.\n"
        "• ⏱️ *10 நிமிட இடைவெளி (10 Mins Time Gap):* ஒவ்வொரு 10 நிமிடத்திற்கும் 5 வினாக்கள் வீதம் (4 Batches = 20 Questions) தானாக வரும்.\n"
        "• 💡 *உடனடி விடை & காரணம்:* நீங்கள் Poll-ல் விடையைத் தேர்ந்தெடுத்தவுடன் சரியா/தவறா என்பதும், தவறானால் சரியான விடையும், அதற்கான முழு விளக்கமும் (Reason) உடனே செய்தியாக வரும்!\n\n"
        "📌 *கட்டளைகள் (Commands):*\n"
        "🔹 `/pollquiz` (அல்லது `/quiz`) - 5 Poll வினாக்கள் + 10 நிமிட தானியங்கி நேரம்\n"
        "🔹 `/subject <tamil|english|gs|aptitude>` - குறிப்பிட்ட பாடப்பிரிவு வினாக்கள்\n"
        "🔹 `/year <2011–2025>` - குறிப்பிட்ட ஆண்டு வினாத்தாள்\n"
        "🔹 `/stop` - 10 நிமிட தானியங்கி வினாக்களை நிறுத்த\n"
        "🔹 `/stats` - உங்கள் மதிப்பெண் விவரம்"
    )
    await update.message.reply_text(welcome, parse_mode="Markdown")

    await send_poll_batch(
        context,
        chat_id=chat_id,
        count=BATCH_SIZE,
        batch_label="Batch 1/4 • Questions 1–5 of 20",
    )
    start_repeating_schedule(context, chat_id)
    await update.message.reply_text(
        "⏰ *10 நிமிட தானியங்கி நேர அட்டவணை தொடங்கப்பட்டது!*\nஅடுத்த 5 Poll வினாக்கள் சரியாக 10 நிமிடங்களில் தானாக வரும்.",
        parse_mode="Markdown",
    )


async def pollquiz_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    save_subscriber(chat_id)
    await send_poll_batch(
        context,
        chat_id=chat_id,
        count=BATCH_SIZE,
        batch_label="Batch 1/4 • Questions 1–5 of 20",
    )
    start_repeating_schedule(context, chat_id)
    await update.message.reply_text(
        "⏰ *அடுத்த 5 Poll வினாக்கள் 10 நிமிட இடைவெளியில் (10 mins time gap) தானாக அனுப்பப்படும்!* (நிறுத்த `/stop` அனுப்பவும்).",
        parse_mode="Markdown",
    )


async def year_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    year = context.args[0] if context.args else None
    valid_years = sorted({q["year"] for q in ALL_QUESTIONS})
    if not year or year not in valid_years:
        await update.message.reply_text(
            f"📅 தயவுசெய்து சரியான ஆண்டைக் குறிப்பிடவும்.\nகிடைக்கும் ஆண்டுகள்: `{', '.join(valid_years)}`\nஉதாரணம்: `/year 2025`",
            parse_mode="Markdown",
        )
        return

    save_subscriber(chat_id)
    await send_poll_batch(
        context,
        chat_id=chat_id,
        count=BATCH_SIZE,
        year_filter=year,
        batch_label=f"{year} PYQ • 5 Questions",
    )
    start_repeating_schedule(context, chat_id, year_filter=year)
    await update.message.reply_text(
        f"⏰ *{year} ஆம் ஆண்டு வினாத்தாளில் இருந்து அடுத்த 5 Poll வினாக்கள் 10 நிமிடங்களில் வரும்!*",
        parse_mode="Markdown",
    )


async def subject_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    raw_arg = " ".join(context.args).strip().lower() if context.args else ""
    subject = SUBJECT_ALIASES.get(raw_arg)
    if not subject:
        await update.message.reply_text(
            "📘 தயவுசெய்து சரியான பாடப்பிரிவைத் தேர்ந்தெடுக்கவும்:\n"
            "`/subject tamil` | `/subject english` | `/subject gs` | `/subject aptitude`",
            parse_mode="Markdown",
        )
        return

    save_subscriber(chat_id)
    await send_poll_batch(
        context,
        chat_id=chat_id,
        count=BATCH_SIZE,
        subject_filter=subject,
        batch_label=f"{subject} • 5 Questions",
    )
    start_repeating_schedule(context, chat_id, subject_filter=subject)
    await update.message.reply_text(
        f"⏰ *{subject} பிரிவிலிருந்து அடுத்த 5 Poll வினாக்கள் 10 நிமிடங்களில் வரும்!*",
        parse_mode="Markdown",
    )


async def stop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    stop_repeating_schedule(context, chat_id)
    await update.message.reply_text(
        "🛑 *10 நிமிட தானியங்கி PollQuiz நிறுத்தப்பட்டது.*\nமீண்டும் தொடங்க `/pollquiz` என அனுப்பவும்.",
        parse_mode="Markdown",
    )


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    session = get_session(context, update.effective_chat.id)
    hist = session.get("history", {})
    total_attempted = len(hist)
    correct_count = sum(1 for v in hist.values() if v)
    await update.message.reply_text(
        f"📈 *உங்கள் TNPSC Group 4 PollQuiz பயிற்சி விவரம்:*\n\n"
        f"• மொத்த வினா வங்கி: *{len(ALL_QUESTIONS)} வினாக்கள் (Tamil, English, GS, Aptitude)*\n"
        f"• நீங்கள் பதிலளித்த Poll-கள்: *{total_attempted}*\n"
        f"• சரியான விடைகள்: *{correct_count}*\n"
        f"• துல்லியம் (Accuracy): *{round((correct_count / total_attempted) * 100, 1) if total_attempted else 0}%*",
        parse_mode="Markdown",
    )


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is not set! Create a .env file or export TELEGRAM_BOT_TOKEN before running bot.py."
        )

    print("=" * 60)
    print("🚀 TNPSC Group 4 Telegram Bot (PollQuiz-Only Mode) is starting...")
    print(f"📚 Loaded {len(ALL_QUESTIONS)} TNPSC Group 4 Questions (2011-2025)")
    print("⏱️ Mode: 5 PollQuiz Questions every 10 Minutes")
    print("📲 Open your bot in Telegram and send /start or /pollquiz")
    print("=" * 60)

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("pollquiz", pollquiz_cmd))
    app.add_handler(CommandHandler("quiz", pollquiz_cmd))
    app.add_handler(CommandHandler("daily", pollquiz_cmd))
    app.add_handler(CommandHandler("year", year_cmd))
    app.add_handler(CommandHandler("subject", subject_cmd))
    app.add_handler(CommandHandler("stop", stop_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(PollAnswerHandler(handle_poll_answer))

    if app.job_queue:
        for sub_chat_id in load_subscribers():
            app.job_queue.run_repeating(
                scheduled_poll_job,
                interval=TIME_GAP_SECONDS,
                first=10,
                chat_id=sub_chat_id,
                name=f"poll_{sub_chat_id}",
            )

    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
