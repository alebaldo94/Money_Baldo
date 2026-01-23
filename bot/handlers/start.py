from telegram import Update
from telegram.ext import ContextTypes
from telegram import CallbackQuery
async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if query.data == "lang_it":
        context.user_data["lang"] = "it"
        await query.edit_message_text("Lingua impostata su Italiano 🇮🇹\nPremi /start per continuare.")
    else:
        context.user_data["lang"] = "en"
        await query.edit_message_text("Language set to English 🇬🇧\nPress /start to continue.")

async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "it")
    if query.data == "saldo":
        if lang == "it":
            await query.edit_message_text("Per vedere il saldo, usa il comando /saldo oppure premi di nuovo /start.")
        else:
            await query.edit_message_text("To see your balance, use /saldo or press /start again.")
    elif query.data == "movimenti":
        if lang == "it":
            await query.edit_message_text("Per vedere i movimenti, usa il comando /movimenti oppure premi di nuovo /start.")
        else:
            await query.edit_message_text("To see your transactions, use /movimenti or press /start again.")
    elif query.data == "paga":
        if lang == "it":
            await query.edit_message_text("Per pagare, usa il comando /paga oppure premi di nuovo /start.")
        else:
            await query.edit_message_text("To pay, use /paga or press /start again.")

"""Start handler for Money Baldo bot."""
from telegram import Update
from telegram.ext import ContextTypes
from bot.database import get_session
from bot.services.auth import get_or_create_user, is_master
from bot.services.buttons import get_main_menu_keyboard, get_language_keyboard

from telegram import Update
from telegram.ext import ContextTypes
from bot.database import get_session
from bot.services.auth import get_or_create_user, is_master


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command.
    
    Args:
        update: Telegram update
        context: Telegram context
    """

    user = update.effective_user
    session = get_session()
    try:
        db_user = get_or_create_user(
            session,
            telegram_id=user.id,
            username=user.username
        )
        # Selezione lingua
        lang = context.user_data.get("lang")
        if not lang:
            await update.message.reply_text(
                "Seleziona la lingua / Select your language:",
                reply_markup=get_language_keyboard()
            )
            return
        is_admin = is_master(db_user)
        if lang == "it":
            role_str = "Amministratore" if is_admin else "Utente"
            welcome_message = f"""
<b>👋 Benvenuto su Money Baldo!</b>

Il tuo ruolo: <b>{role_str}</b>

Money Baldo ti aiuta a gestire le spese condivise di Spotify tra amici.

Usa i pulsanti qui sotto per navigare tra le funzioni principali.
"""
        else:
            role_str = "Administrator" if is_admin else "User"
            welcome_message = f"""
<b>👋 Welcome to Money Baldo!</b>

Your role: <b>{role_str}</b>

Money Baldo helps you manage shared Spotify expenses among friends.

Use the buttons below to navigate the main features.
"""
        await update.message.reply_html(welcome_message, reply_markup=get_main_menu_keyboard(lang))
    finally:
        session.close()
