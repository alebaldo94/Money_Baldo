"""Main entry point for Money Baldo Telegram bot."""

import logging
from logging.handlers import RotatingFileHandler
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
    ContextTypes
)

from bot.config import TELEGRAM_BOT_TOKEN, DEBUG, LOG_FILE
from bot.database import init_db
from bot.handlers.start import start
from telegram.ext import CallbackQueryHandler
from bot.handlers import start as start_handler
from bot.handlers.client import (
    saldo,
    movimenti,
    paga_start,
    paga_amount,
    paga_image,
    paga_confirm,
    cancel_payment,
    PAYMENT_AMOUNT,
    PAYMENT_IMAGE,
    PAYMENT_CONFIRM
)
from bot.handlers.master import (
    utenti,
    movimenti_all,
    conferma,
    rifiuta,
    set_costo_start,
    set_costo_input,
    cancel_set_costo,
    SET_COST_INPUT,
    saldi_master,
    movimenti_utente,
    movimenti_utente_callback,
    movimenti_back_callback,
    set_giorno_start,
    set_giorno_input,
    cancel_set_giorno,
    SET_DAY_INPUT
)

# Set up logging with file rotation
log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
log_level = logging.DEBUG if DEBUG else logging.INFO

# Console handler
logging.basicConfig(format=log_format, level=log_level)

# File handler with rotation (max 5MB, keep 5 backup files)
file_handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=5*1024*1024,
    backupCount=5,
    encoding='utf-8'
)
file_handler.setFormatter(logging.Formatter(log_format))
file_handler.setLevel(log_level)

# Add file handler to root logger
logging.getLogger().addHandler(file_handler)

logger = logging.getLogger(__name__)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle errors."""
    logger.error(msg="Exception while handling an update:", exc_info=context.error)


def main():
    """Start the bot."""
    # Initialize database
    init_db()
    logger.info("Database initialized.")
    
    # Create application
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Add handlers

    # Start handler
    application.add_handler(CommandHandler("start", start))
    # CallbackQueryHandler per pulsanti inline
    application.add_handler(CallbackQueryHandler(start_handler.language_callback, pattern="^lang_"))
    application.add_handler(CallbackQueryHandler(start_handler.menu_callback, pattern="^(saldo|movimenti|paga|request_association)$"))
    application.add_handler(CallbackQueryHandler(start_handler.master_callback, pattern="^(master_|back_to_menu)"))
    application.add_handler(CallbackQueryHandler(start_handler.association_callback, pattern="^assoc_"))

    
    # Client handlers
    application.add_handler(CommandHandler("saldo", saldo))
    application.add_handler(CommandHandler("movimenti", movimenti))
    
    # Payment conversation handler
    paga_conversation = ConversationHandler(
        entry_points=[CommandHandler("paga", paga_start)],
        states={
            PAYMENT_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, paga_amount)],
            PAYMENT_IMAGE: [
                MessageHandler(filters.PHOTO, paga_image),
                CommandHandler("cancel", cancel_payment)
            ],
            PAYMENT_CONFIRM: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, paga_confirm),
                CommandHandler("cancel", cancel_payment)
            ]
        },
        fallbacks=[CommandHandler("cancel", cancel_payment)]
    )
    application.add_handler(paga_conversation)
    
    # Master handlers
    application.add_handler(CommandHandler("utenti", utenti))
    application.add_handler(CommandHandler("movimenti_all", movimenti_all))
    application.add_handler(CommandHandler("conferma", conferma))
    application.add_handler(CommandHandler("rifiuta", rifiuta))
    application.add_handler(CommandHandler("saldi_master", saldi_master))
    application.add_handler(CommandHandler("movimenti_utente", movimenti_utente))

    # Callback handlers per movimenti utente
    application.add_handler(CallbackQueryHandler(movimenti_utente_callback, pattern="^mov_user_"))
    application.add_handler(CallbackQueryHandler(movimenti_back_callback, pattern="^mov_back$"))
    
    # Set cost conversation handler
    set_cost_conversation = ConversationHandler(
        entry_points=[CommandHandler("set_costo", set_costo_start)],
        states={
            SET_COST_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_costo_input)]
        },
        fallbacks=[CommandHandler("cancel", cancel_set_costo)]
    )
    application.add_handler(set_cost_conversation)

    # Set billing day conversation handler
    set_day_conversation = ConversationHandler(
        entry_points=[CommandHandler("set_giorno", set_giorno_start)],
        states={
            SET_DAY_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_giorno_input)]
        },
        fallbacks=[CommandHandler("cancel", cancel_set_giorno)]
    )
    application.add_handler(set_day_conversation)
    
    # Error handler
    application.add_error_handler(error_handler)
    
    # Start the bot
    logger.info("Starting Money Baldo bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
