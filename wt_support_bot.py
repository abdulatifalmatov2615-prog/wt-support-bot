"""
WT (World Transact) Support Bot
--------------------------------
"""

import logging
import os
from datetime import datetime

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

BOT_TOKEN = os.environ.get("WT_BOT_TOKEN", "")

ADMIN_CHAT_IDS = [
    824722010,
]

FAQ = [
    ("backup", "How do I add a backup?", (
        "Tap the phone icon at the top right of the main screen. "
        "You can add a phone number or an email as backup — either "
        "one works, you only need one."
    )),
    ("country", "How do I pick my country?", (
        "Tap the map and select your country directly, or type it "
        "into the search field at the top of the screen."
    )),
    ("card", "Card isn't being accepted", (
        "Tap the card icon at the top left to switch the search field "
        "into card-entry mode, then type your card number there."
    )),
    ("other", "Something else", None),
]

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("wt_support_bot")

awaiting_report = set()


def build_menu_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(label, callback_data=key)]
        for key, label, _ in FAQ
    ]
    return InlineKeyboardMarkup(buttons)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hi, this is WT Support. What do you need help with?",
        reply_markup=build_menu_keyboard(),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start(update, context)


async def handle_menu_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    choice_key = query.data

    match = next((f for f in FAQ if f[0] == choice_key), None)
    if match is None:
        return

    _, label, answer = match
    if answer:
        await query.edit_message_text(
            f"<b>{label}</b>\n\n{answer}\n\nAnything else?",
            parse_mode=ParseMode.HTML,
            reply_markup=build_menu_keyboard(),
        )
    else:
        awaiting_report.add(query.from_user.id)
        await query.edit_message_text(
            "No problem — describe what's going on and I'll pass it "
            "straight to the WT team."
        )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message_text = update.message.text

    awaiting_report.discard(user.id)

    if not ADMIN_CHAT_IDS:
        logger.warning("No ADMIN_CHAT_IDS configured — report was not forwarded.")
        await update.message.reply_text(
            "Thanks — your report was received, but support forwarding "
            "isn't fully configured yet. Please try again shortly."
        )
        return

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    username = f"@{user.username}" if user.username else "(no username)"

    report = (
        f"🚨 <b>New WT Support Report</b>\n"
        f"<b>From:</b> {user.full_name} {username}\n"
        f"<b>User ID:</b> <code>{user.id}</code>\n"
        f"<b>Time:</b> {timestamp}\n\n"
        f"<b>Message:</b>\n{message_text}"
    )

    delivered = False
    for admin_id in ADMIN_CHAT_IDS:
        try:
            await context.bot.send_message(
                chat_id=admin_id, text=report, parse_mode=ParseMode.HTML
            )
            delivered = True
        except Exception as exc:
            logger.error("Failed to forward report to %s: %s", admin_id, exc)

    if delivered:
        await update.message.reply_text(
            "Got it — your report has been sent to the WT team. "
            "We'll follow up if we need more details.\n\n"
            "Need anything else? Type /help to see quick answers."
        )
    else:
        await update.message.reply_text(
            "Your report was received, but we couldn't deliver it to "
            "the team right now. Please try again shortly."
        )


def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit(
            "No bot token found. Set it with:\n"
            '  export WT_BOT_TOKEN="your-token-here"\n'
            "before running this script."
        )

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CallbackQueryHandler(handle_menu_choice))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("WT Support Bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
