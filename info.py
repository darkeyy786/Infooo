import asyncio
import logging
import aiosqlite
import httpx
from functools import wraps
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
    CallbackQueryHandler,
    filters,
)

# ---------------- CONFIG ----------------
BOT_TOKEN = "AAE7D40zqn8BE_gPt9qfBLacSmOK0sN8Qds"
ADMIN_ID = 5619786279
DB_FILE = "points.db"

CHANNEL_LINK = "https://t.me/+UrIVT1HNepAyZDk1"
OSINT_BASE = "https://osint.stormx.pw/index.cpp?key=dark"

# ---------------- LOGGING ----------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# ---------------- DB ----------------
async def init_db():
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            """CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                points INTEGER DEFAULT 0,
                blocked INTEGER DEFAULT 0
            )"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS codes (
                code TEXT PRIMARY KEY,
                points INTEGER
            )"""
        )
        await db.commit()

async def add_user(user_id: int):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, points, blocked) VALUES (?, 0, 0)",
            (user_id,),
        )
        await db.commit()

async def update_points(user_id: int, points: int):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "UPDATE users SET points = points + ? WHERE user_id = ?",
            (points, user_id),
        )
        await db.commit()

async def get_points(user_id: int) -> int:
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute(
            "SELECT points FROM users WHERE user_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

async def block_user(user_id: int):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("UPDATE users SET blocked = 1 WHERE user_id = ?", (user_id,))
        await db.commit()

async def redeem_code(user_id: int, code: str) -> str:
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute("SELECT points FROM codes WHERE code = ?", (code,)) as cur:
            row = await cur.fetchone()
            if row:
                points = row[0]
                await update_points(user_id, points)
                await db.execute("DELETE FROM codes WHERE code = ?", (code,))
                await db.commit()
                return f"✅ Code redeemed! You got {points} points."
            else:
                return "❌ Invalid or already used code."

# ---------------- DECORATORS ----------------
def admin_only(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id != ADMIN_ID:
            await update.message.reply_text("⛔ You are not allowed to use this command.")
            return
        return await func(update, context)
    return wrapper

# ---------------- USER HANDLERS ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await add_user(user.id)

    keyboard = [
        [InlineKeyboardButton("⭐ Check Points", callback_data="check_points")],
        [InlineKeyboardButton("🎁 Earn +2 via Referral", callback_data="earn_points")],
        [InlineKeyboardButton("📢 Join Channel", url=CHANNEL_LINK)],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"👋 Hello {user.first_name}!\nWelcome to Points Bot.\nChoose an option below:",
        reply_markup=reply_markup,
    )

async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if query.data == "check_points":
        points = await get_points(user_id)
        await query.edit_message_text(f"⭐ You have {points} points.")

    elif query.data == "earn_points":
        await update_points(user_id, 2)
        points = await get_points(user_id)
        await query.edit_message_text(
            f"✅ You earned 2 referral points!\nNow you have {points} points."
        )

async def points(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    pts = await get_points(user_id)
    await update.message.reply_text(f"⭐ Your points: {pts}")

async def redeem(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await update.message.reply_text("Usage: /redeem <code>")
        return
    code = context.args[0]
    msg = await redeem_code(update.effective_user.id, code)
    await update.message.reply_text(msg)

# ---------------- OSINT HANDLERS ----------------
async def fetch_osint(url: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(url)
            if r.status_code == 200:
                return r.text.strip()
            return f"❌ Error: HTTP {r.status_code}"
    except Exception as e:
        return f"⚠️ Failed: {e}"

async def num_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /num <number>")
        return
    number = context.args[0]
    url = f"{OSINT_BASE}&number={number}"
    result = await fetch_osint(url)
    await update.message.reply_text(f"📱 Number Info:\n{result}")

async def vehicle_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /vehicle <vehicle_no>")
        return
    vehicle = context.args[0]
    url = f"{OSINT_BASE}&vehicle={vehicle}"
    result = await fetch_osint(url)
    await update.message.reply_text(f"🚗 Vehicle Info:\n{result}")

async def aadhaar_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /aadhaar <aadhaar_no>")
        return
    aadhaar = context.args[0]
    url = f"{OSINT_BASE}&aadhaar={aadhaar}"
    result = await fetch_osint(url)
    await update.message.reply_text(f"🆔 Aadhaar Info:\n{result}")

async def upi_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /upi <upi_id>")
        return
    upi = context.args[0]
    url = f"{OSINT_BASE}&upi={upi}"
    result = await fetch_osint(url)
    await update.message.reply_text(f"💳 UPI Info:\n{result}")

# ---------------- ADMIN HANDLERS ----------------
@admin_only
async def addpoints(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 2:
        await update.message.reply_text("Usage: /addpoints <user_id> <points>")
        return
    user_id = int(context.args[0])
    pts = int(context.args[1])
    await update_points(user_id, pts)
    await update.message.reply_text(f"✅ Added {pts} points to {user_id}")

@admin_only
async def block(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await update.message.reply_text("Usage: /block <user_id>")
        return
    user_id = int(context.args[0])
    await block_user(user_id)
    await update.message.reply_text(f"⛔ User {user_id} has been blocked.")

@admin_only
async def gen_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 2:
        await update.message.reply_text("Usage: /gencode <code> <points>")
        return
    code = context.args[0]
    pts = int(context.args[1])
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("INSERT OR REPLACE INTO codes (code, points) VALUES (?, ?)", (code, pts))
        await db.commit()
    await update.message.reply_text(f"🎁 Code '{code}' created for {pts} points.")

# ---------------- MAIN ----------------
async def main():
    logger.info("Bot starting...")
    await init_db()

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    # User commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("points", points))
    app.add_handler(CommandHandler("redeem", redeem))
    app.add_handler(CallbackQueryHandler(button_click))

    # OSINT commands
    app.add_handler(CommandHandler("num", num_info))
    app.add_handler(CommandHandler("vehicle", vehicle_info))
    app.add_handler(CommandHandler("aadhaar", aadhaar_info))
    app.add_handler(CommandHandler("upi", upi_info))

    # Admin commands
    app.add_handler(CommandHandler("addpoints", addpoints))
    app.add_handler(CommandHandler("block", block))
    app.add_handler(CommandHandler("gencode", gen_code))

    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    await app.updater.idle()

if __name__ == "__main__":
    asyncio.run(main())