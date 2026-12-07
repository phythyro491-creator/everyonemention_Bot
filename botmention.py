
import sqlite3
from html import escape
import asyncio
import os

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.constants import ParseMode
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

if not TOKEN:
    raise ValueError("Bot Token is missing!")


# Database
db = sqlite3.connect("members.db", check_same_thread=False)

db.execute("""
CREATE TABLE IF NOT EXISTS members (
    chat_id INTEGER,
    user_id INTEGER,
    first_name TEXT,
    username TEXT,
    PRIMARY KEY (chat_id, user_id)
)
""")
db.commit()


# Save members
async def save_member(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user = update.effective_user
    chat = update.effective_chat

    if not user or user.is_bot:
        return

    if chat.type not in ["group", "supergroup"]:
        return

    db.execute("""
    INSERT OR REPLACE INTO members
    (chat_id, user_id, first_name, username)
    VALUES (?, ?, ?, ?)
    """, (
        chat.id,
        user.id,
        user.first_name,
        user.username
    ))

    db.commit()


# Check admin
async def is_admin(chat_id, user_id, context):

    member = await context.bot.get_chat_member(
        chat_id, user_id
    )

    return member.status in ["administrator", "creator"]


# Mention everyone
async def mention_everyone(chat_id, user_id, context):

    if not await is_admin(chat_id, user_id, context):

        await context.bot.send_message(
            chat_id,
            "Only admins can use this feature!"
        )
        return

    rows = db.execute("""
    SELECT user_id, first_name
    FROM members
    WHERE chat_id = ?
    ORDER BY first_name
    """, (chat_id,)).fetchall()

    if not rows:

        await context.bot.send_message(
            chat_id,
            "No members found!"
        )
        return

    await context.bot.send_message(
        chat_id,
        f"🔔 Attention Everyone! Total: {len(rows)}"
    )

    # Send 5 mentions per message
    for i in range(0, len(rows), 5):

        group = rows[i:i + 5]

        message = "\n".join(
            f'<a href="tg://user?id={uid}">{escape(name)}</a>'
            for uid, name in group
        )

        await context.bot.send_message(
            chat_id,
            message,
            parse_mode=ParseMode.HTML
        )

        await asyncio.sleep(1)


# Start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.message.reply_text(
        "Welcome to Mention Everyone Bot!\n\n"
        "/panel - Open Menu\n"
        "/everyone - Mention Everyone"
    )


# Panel
async def panel(update: Update, context: ContextTypes.DEFAULT_TYPE):

    keyboard = [
        [
            InlineKeyboardButton(
                "🔔 Mention Everyone",
                callback_data="everyone"
            )
        ]
    ]

    await update.message.reply_text(
        "📌 Mention Everyone Menu",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )



# Everyone command
async def everyone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await mention_everyone(
        update.effective_chat.id,
        update.effective_user.id,
        context
    )


# Button
async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "everyone":
        await mention_everyone(
            query.message.chat.id,
            query.from_user.id,
            context
        )


# @everyone text
async def everyone_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text.strip() == "@everyone":
        await mention_everyone(
            update.effective_chat.id,
            update.effective_user.id,
            context
        )


# Post Init
async def post_init(app):
    await app.bot.set_my_commands([
        ("start", "Start the bot"),
        ("panel", "Open bot menu"),
        ("everyone", "Mention everyone"),
    ])


# Main
def main():
    app = (
        ApplicationBuilder()
        .token(TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("panel", panel))
    app.add_handler(CommandHandler("everyone", everyone))

    app.add_handler(CallbackQueryHandler(button_click))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            everyone_text
        )
    )

    app.add_handler(
        MessageHandler(
            filters.ChatType.GROUPS & ~filters.StatusUpdate.ALL,
            save_member
        ),
        group=1
    )

    print("Mention Everyone Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
