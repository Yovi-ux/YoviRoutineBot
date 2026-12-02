
import os
import sqlite3
import logging
import asyncio

from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# ==================================================
# YOVIROUTINEBOT - SINGLE FILE EDITION
# ==================================================

BOT_TOKEN = "9135934358:AAFds42EwZelaipAi0BgIngmIFQMFicFRkI
"

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "yovi_routine.db"

TZ = ZoneInfo("Asia/Kolkata")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logger = logging.getLogger("YoviRoutineBot")


def now():
    return datetime.now(TZ)


def today():
    return now().date().isoformat()


# ==================================================
# DATABASE - AUTOMATICALLY CREATED
# ==================================================

def connect():
    return sqlite3.connect(DB_FILE)


def init_db():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users(
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                joined TEXT
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS activities(
                day TEXT,
                event_id TEXT,
                status TEXT,
                PRIMARY KEY(day,event_id)
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS goals(
                day TEXT,
                goal_id TEXT,
                completed INTEGER DEFAULT 0,
                PRIMARY KEY(day,goal_id)
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS notifications(
                day TEXT,
                event_id TEXT,
                stage TEXT,
                PRIMARY KEY(day,event_id,stage)
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS trades(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                created TEXT,
                symbol TEXT,
                side TEXT,
                amount REAL,
                result REAL
            )
        """)


def register_user(user):
    with connect() as con:
        con.execute("""
            INSERT OR IGNORE INTO users
            VALUES(?,?,?)
        """, (user.id, user.username or "", now().isoformat()))


def get_users():
    with connect() as con:
        return [r[0] for r in con.execute(
            "SELECT user_id FROM users"
        ).fetchall()]


def save_status(day, event_id, status):
    with connect() as con:
        con.execute("""
            INSERT INTO activities VALUES(?,?,?)
            ON CONFLICT(day,event_id)
            DO UPDATE SET status=excluded.status
        """, (day, event_id, status))


def get_status(day, event_id):
    with connect() as con:
        row = con.execute("""
            SELECT status FROM activities
            WHERE day=? AND event_id=?
        """, (day, event_id)).fetchone()

    return row[0] if row else "pending"


def toggle_goal(goal_id):
    with connect() as con:
        row = con.execute("""
            SELECT completed FROM goals
            WHERE day=? AND goal_id=?
        """, (today(), goal_id)).fetchone()

        value = 0 if row and row[0] else 1

        con.execute("""
            INSERT INTO goals VALUES(?,?,?)
            ON CONFLICT(day,goal_id)
            DO UPDATE SET completed=excluded.completed
        """, (today(), goal_id, value))


def get_goal(goal_id, day=None):
    day = day or today()

    with connect() as con:
        row = con.execute("""
            SELECT completed FROM goals
            WHERE day=? AND goal_id=?
        """, (day, goal_id)).fetchone()

    return bool(row[0]) if row else False


def claim_notification(day, event_id, stage):
    with connect() as con:
        cur = con.execute("""
            INSERT OR IGNORE INTO notifications
            VALUES(?,?,?)
        """, (day, event_id, stage))

        return cur.rowcount == 1


# ==================================================
# COMPLETE DAILY ROUTINE
# ==================================================

ROUTINE = [
    ("wake", "05:30", "🌅 Wake Up",
     "Freshen up, meditate for 5 minutes and enjoy a peaceful morning."),

    ("water_0530", "05:30", "💧 Water Reminder",
     "Drink 250 ml water.", 250),

    ("exercise", "06:00", "💪 Exercise",
     "Warm-up, workout, walking and stretching."),

    ("water_0640", "06:40", "💧 Water Reminder",
     "Drink 250 ml water around exercise.", 250),

    ("care", "07:00", "🚿 Personal Care",
     "Bath, healthy breakfast and get ready for college."),

    ("water_0700", "07:00", "💧 Water Reminder",
     "Drink 250 ml water.", 250),

    ("phone_morning", "07:30", "📱 Morning Phone Time",
     "WhatsApp, important messages and notifications."),

    ("college", "08:00", "📚 College Time",
     "Attend classes, focus on studies and complete notes."),

    ("water_1000", "10:00", "💧 Water Reminder",
     "Drink 300 ml water.", 300),

    ("water_1130", "11:30", "💧 Water Reminder",
     "Drink 250 ml water.", 250),

    ("water_1300", "13:00", "💧 Water Reminder",
     "Drink 250 ml water.", 250),

    ("lunch", "14:00", "🍱 Lunch Time",
     "Healthy lunch and some rest."),

    ("water_1430", "14:30", "💧 Water Reminder",
     "Drink 250 ml water.", 250),

    ("phone_afternoon", "14:45", "📱 Social Media",
     "Instagram and WhatsApp. Avoid endless scrolling."),

    ("trading", "15:00", "📈 Crypto Trading",
     "Market analysis, chart study, backtesting and trading journal."),

    ("water_1630", "16:30", "💧 Water Reminder",
     "Drink 300 ml water.", 300),

    ("enjoyment", "17:00", "❤️ Life Enjoyment",
     "Friends, family, nature, music, games and hobbies."),

    ("skills", "18:00", "🧠 Skill Development",
     "Learn new skills, improve trading knowledge and read books."),

    ("water_1830", "18:30", "💧 Water Reminder",
     "Drink 300 ml water.", 300),

    ("study", "19:30", "📖 Study Time",
     "College homework, revision and exam preparation."),

    ("water_2000", "20:00", "💧 Water Reminder",
     "Drink 250 ml water.", 250),

    ("phone_night", "20:30", "📱 Night Phone Time",
     "Check important messages and notifications."),

    ("dinner", "21:00", "🍽️ Dinner Time",
     "Healthy dinner and quality family time."),

    ("water_2100", "21:00", "💧 Water Reminder",
     "Drink 100 ml water.", 100),

    ("review", "21:30", "📝 Daily Review",
     "Review today's performance, remember 3 good moments and plan tomorrow."),

    ("sleep", "22:00", "😴 Sleep Time",
     "Relax your mind and sleep peacefully.")
]

GOALS = [
    ("fitness", "💪 Fitness completed"),
    ("college", "📚 College completed"),
    ("trading", "📈 Trading practice completed"),
    ("study", "📖 Study completed"),
    ("skill", "🧠 New skill learned"),
    ("phone", "📱 Phone usage controlled"),
    ("family", "❤️ Family time completed"),
    ("sleep", "😴 Slept on time")
]

# ==================================================
# KEYBOARDS
# ==================================================

def main_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📅 Daily Routine", callback_data="routine"),
            InlineKeyboardButton("📊 Progress", callback_data="progress")
        ],
        [
            InlineKeyboardButton("💧 Water Tracker", callback_data="water"),
            InlineKeyboardButton("🎯 Daily Goals", callback_data="goals")
        ],
        [
            InlineKeyboardButton("📈 Trading Journal", callback_data="trading"),
            InlineKeyboardButton("🔔 Reminders", callback_data="reminders")
        ],
        [
            InlineKeyboardButton("📆 Weekly Report", callback_data="weekly")
        ]
    ])


def status_keyboard(event_id, day):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Done",
                callback_data=f"status|{day}|{event_id}|done"
            ),
            InlineKeyboardButton(
                "⏳ Pending",
                callback_data=f"status|{day}|{event_id}|pending"
            )
        ]
    ])


# ==================================================
# START AND MENU
# ==================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_user(update.effective_user)

    await update.message.reply_text(
        "🔥 WELCOME TO YOVIROUTINEBOT\n\n"
        "Your Discipline. Your Success. 📈\n\n"
        "Your personal daily routine assistant is ready!\n\n"
        "Choose your dashboard option:",
        reply_markup=main_keyboard()
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_user(update.effective_user)

    await update.message.reply_text(
        "🤖 YoviRoutineBot Dashboard",
        reply_markup=main_keyboard()
    )


# ==================================================
# DAILY ROUTINE DISPLAY
# ==================================================

async def show_routine(query):
    day = today()
    lines = ["📅 YOUR DAILY ROUTINE\n"]

    for item in ROUTINE:
        event_id, event_time, title, description = item[:4]
        status = get_status(day, event_id)

        symbol = "✅" if status == "done" else "⬜"

        lines.append(f"{symbol} {event_time} - {title}")

    await query.message.reply_text("\n".join(lines))


# ==================================================
# GOALS
# ==================================================

async def show_goals(query):
    keyboard = []

    for goal_id, title in GOALS:
        symbol = "✅" if get_goal(goal_id) else "⬜"

        keyboard.append([
            InlineKeyboardButton(
                f"{symbol} {title}",
                callback_data=f"goal|{goal_id}"
            )
        ])

    await query.message.reply_text(
        "🎯 YOUR DAILY GOALS\n\n"
        "Tap a goal to mark it complete:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ==================================================
# PROGRESS
# ==================================================

def daily_counts(day=None):
    day = day or today()

    completed = sum(
        get_status(day, item[0]) == "done"
        for item in ROUTINE
    )

    goals_done = sum(
        get_goal(goal_id, day)
        for goal_id, _ in GOALS
    )

    return completed, len(ROUTINE), goals_done, len(GOALS)


async def show_progress(query):
    completed, total, goals_done, goals_total = daily_counts()

    percent = round(completed / total * 100)

    await query.message.reply_text(
        "📊 DAILY PROGRESS REPORT\n\n"
        f"Activities: {completed}/{total}\n"
        f"Progress: {percent}%\n\n"
        f"Daily goals: {goals_done}/{goals_total}\n\n"
        "🔥 Keep improving every day!"
    )


# ==================================================
# WATER TRACKER
# ==================================================

async def show_water(query):
    water_items = [
        item for item in ROUTINE if len(item) == 5
    ]

    target = sum(item[4] for item in water_items)

    completed = sum(
        item[4] for item in water_items
        if get_status(today(), item[0]) == "done"
    )

    lines = [
        "💧 WATER TRACKER",
        "",
        f"Daily scheduled total: {target} ml",
        f"Completed: {completed} ml",
        f"Remaining: {max(0, target - completed)} ml",
        "",
        "Water reminders:"
    ]

    keyboard = []

    for item in water_items:
        event_id, event_time, title, description, amount = item

        symbol = "✅" if get_status(today(), event_id) == "done" else "⬜"

        lines.append(f"{symbol} {event_time} - {amount} ml")

        keyboard.append([
            InlineKeyboardButton(
                f"{symbol} Mark {amount} ml",
                callback_data=f"status|{today()}|{event_id}|done"
            )
        ])

    await query.message.reply_text(
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ==================================================
# TRADING JOURNAL
# ==================================================

async def trading_help(query):
    await query.message.reply_text(
        "📈 TRADING JOURNAL\n\n"
        "Save a trade using:\n\n"
        "/trade BTCUSDT BUY 100 5\n\n"
        "Format:\n"
        "/trade SYMBOL SIDE AMOUNT RESULT\n\n"
        "Example values are for demonstration only."
    )


async def trade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 4:
        await update.message.reply_text(
            "Use:\n/trade BTCUSDT BUY 100 5"
        )
        return

    symbol, side, amount, result = context.args

    if side.upper() not in ("BUY", "SELL"):
        await update.message.reply_text("Side must be BUY or SELL.")
        return

    try:
        amount = float(amount)
        result = float(result)
    except ValueError:
        await update.message.reply_text(
            "Amount and result must be numbers."
        )
        return

    with connect() as con:
        con.execute("""
            INSERT INTO trades
            (user_id,created,symbol,side,amount,result)
            VALUES(?,?,?,?,?,?)
        """, (
            update.effective_user.id,
            now().isoformat(),
            symbol.upper(),
            side.upper(),
            amount,
            result
        ))

    await update.message.reply_text(
        "✅ Trade saved!\n\n"
        f"Symbol: {symbol.upper()}\n"
        f"Side: {side.upper()}\n"
        f"Amount: {amount}\n"
        f"Result: {result}"
    )


# ==================================================
# WEEKLY REPORT
# ==================================================

async def show_weekly(query):
    completed = 0
    total = 0
    goals_completed = 0

    for offset in range(7):
        day = (now().date() - timedelta(days=offset)).isoformat()

        done, count, goal_done, _ = daily_counts(day)

        completed += done
        total += count
        goals_completed += goal_done

    percent = round(completed / total * 100) if total else 0

    await query.message.reply_text(
        "📆 LAST 7 DAYS REPORT\n\n"
        f"Activities completed: {completed}/{total}\n"
        f"Activity completion: {percent}%\n"
        f"Goals completed: {goals_completed}\n\n"
        "🔥 Keep your discipline strong!"
    )


# ==================================================
# REMINDER SETTINGS
# ==================================================

async def show_reminders(query):
    await query.message.reply_text(
        "🔔 YOVIROUTINEBOT REMINDERS\n\n"
        "✅ Reminder 5 minutes before\n"
        "✅ Reminder at exact start time\n"
        "✅ Water reminders\n\n"
        "Timezone: Asia/Kolkata\n"
        "Reminder mode: BOTH"
    )


# ==================================================
# CALLBACK HANDLER
# ==================================================

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "routine":
        await show_routine(query)

    elif data == "progress":
        await show_progress(query)

    elif data == "water":
        await show_water(query)

    elif data == "goals":
        await show_goals(query)

    elif data == "trading":
        await trading_help(query)

    elif data == "reminders":
        await show_reminders(query)

    elif data == "weekly":
        await show_weekly(query)

    elif data.startswith("status|"):
        _, day, event_id, status = data.split("|")

        save_status(day, event_id, status)

        await query.message.reply_text(
            f"✅ {event_id} updated: {status.upper()}"
        )

    elif data.startswith("goal|"):
        goal_id = data.split("|", 1)[1]

        toggle_goal(goal_id)

        await show_goals(query)


# ==================================================
# AUTOMATIC REMINDER ENGINE
# ==================================================

async def send_reminder(app, user_id, item, stage, day):
    event_id, event_time, title, description = item[:4]

    if stage == "before":
        message = (
            "⏰ 5 MINUTES LEFT!\n\n"
            f"{title}\n\n"
            f"{description}\n\n"
            "Get ready! 🔥"
        )
    else:
        message = (
            "🔔 ACTIVITY STARTED!\n\n"
            f"{title}\n\n"
            f"{description}\n\n"
            "Stay disciplined! 📈"
        )

    try:
        await app.bot.send_message(
            chat_id=user_id,
            text=message,
            reply_markup=status_keyboard(event_id, day)
        )
    except Exception:
        logger.exception("Reminder delivery failed for %s", user_id)


async def reminder_engine(app):
    logger.info("Reminder engine started.")

    while True:
        try:
            current = now()
            day = current.date().isoformat()
            current_minute = current.hour * 60 + current.minute

            for item in ROUTINE:
                event_id, event_time = item[0], item[1]

                hour, minute = map(int, event_time.split(":"))
                start_minute = hour * 60 + minute

                stages = [
                    ("before", start_minute - 5),
                    ("start", start_minute)
                ]

                for stage, target_minute in stages:
                    if current_minute != target_minute:
                        continue

                    if not claim_notification(day, event_id, stage):
                        continue

                    for user_id in get_users():
                        await send_reminder(
                            app, user_id, item, stage, day
                        )

        except Exception:
            logger.exception("Reminder engine error")

        await asyncio.sleep(10)


async def post_init(app):
    app.create_task(reminder_engine(app))


# ==================================================
# REPORT COMMAND
# ==================================================

async def report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    completed, total, goals_done, goals_total = daily_counts()

    await update.message.reply_text(
        "📊 YOUR DAILY REPORT\n\n"
        f"Activities: {completed}/{total}\n"
        f"Goals: {goals_done}/{goals_total}\n"
        f"Progress: {round(completed / total * 100)}%\n\n"
        "Discipline = Success 📈"
    )


async def weekly(update: Update, context: ContextTypes.DEFAULT_TYPE):
    completed = 0
    total = 0

    for offset in range(7):
        day = (now().date() - timedelta(days=offset)).isoformat()
        done, count, _, _ = daily_counts(day)
        completed += done
        total += count

    percent = round(completed / total * 100) if total else 0

    await update.message.reply_text(
        "📆 WEEKLY REPORT\n\n"
        f"Activities: {completed}/{total}\n"
        f"Completion: {percent}%"
    )


# ==================================================
# MAIN FUNCTION
# ==================================================

def main():
    if not BOT_TOKEN or BOT_TOKEN == "PASTE_YOUR_BOTFATHER_TOKEN_HERE":
        raise ValueError(
            "Please add your BotFather token inside BOT_TOKEN."
        )

    init_db()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CommandHandler("trade", trade))
    app.add_handler(CommandHandler("report", report))
    app.add_handler(CommandHandler("weekly",
