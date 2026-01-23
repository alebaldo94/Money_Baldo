"""Start handler for Money Baldo bot."""

import logging
from telegram import Update
from telegram.ext import ContextTypes
from bot.database import get_session
from bot.services.auth import get_or_create_user, is_master
from bot.services.buttons import get_main_menu_keyboard, get_language_keyboard

logger = logging.getLogger(__name__)


async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle language selection callback."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user

    if query.data == "lang_it":
        context.user_data["lang"] = "it"
        logger.info(f"LANGUAGE SET - User: {user.username} (ID: {user.id}) - Language: IT")
        await query.edit_message_text("Lingua impostata su Italiano\nPremi /start per continuare.")
    else:
        context.user_data["lang"] = "en"
        logger.info(f"LANGUAGE SET - User: {user.username} (ID: {user.id}) - Language: EN")
        await query.edit_message_text("Language set to English\nPress /start to continue.")


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle main menu button callbacks."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = context.user_data.get("lang", "it")

    logger.info(f"MENU CALLBACK - User: {user.username} (ID: {user.id}) - Action: {query.data}")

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


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command.

    Args:
        update: Telegram update
        context: Telegram context
    """
    user = update.effective_user
    logger.info(f"CMD /start - User: {user.username} (ID: {user.id})")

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
            logger.info(f"LANGUAGE PROMPT - User: {user.username} (ID: {user.id})")
            await update.message.reply_text(
                "Seleziona la lingua / Select your language:",
                reply_markup=get_language_keyboard()
            )
            return

        is_admin = is_master(db_user)
        logger.info(f"USER LOGIN - User: {user.username} (ID: {user.id}) - Role: {'MASTER' if is_admin else 'CLIENT'}")

        if lang == "it":
            role_str = "Amministratore" if is_admin else "Utente"
            welcome_message = f"""
<b>Benvenuto su Money Baldo!</b>

Il tuo ruolo: <b>{role_str}</b>

Money Baldo ti aiuta a gestire le spese condivise di Spotify tra amici.

Usa i pulsanti qui sotto per navigare tra le funzioni principali.
"""
        else:
            role_str = "Administrator" if is_admin else "User"
            welcome_message = f"""
<b>Welcome to Money Baldo!</b>

Your role: <b>{role_str}</b>

Money Baldo helps you manage shared Spotify expenses among friends.

Use the buttons below to navigate the main features.
"""
        await update.message.reply_html(welcome_message, reply_markup=get_main_menu_keyboard(lang))
    finally:
        session.close()
