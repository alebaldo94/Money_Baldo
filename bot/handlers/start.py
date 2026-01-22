"""Start handler for Money Baldo bot."""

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
        # Get or create user in database
        db_user = get_or_create_user(
            session,
            telegram_id=user.id,
            username=user.username
        )
        
        # Send welcome message
        is_admin = is_master(db_user)
        role_str = "Administrator" if is_admin else "User"
        
        welcome_message = f"""
<b>👋 Welcome to Money Baldo!</b>

Your role: <b>{role_str}</b>

Money Baldo is a bot that helps manage shared Spotify account expenses among friends.

<b>Available commands:</b>

<b>For Everyone:</b>
/start - Show this welcome message
/saldo - Check your balance
/movimenti - View your transaction history

<b>For Users (Clients):</b>
/paga - Submit a payment

<b>For Administrators:</b>
/utenti - List all users
/movimenti_all - View all transactions
/conferma - Approve a pending payment
/rifiuta - Reject a pending payment
/set_costo - Set monthly Spotify cost

Need help? Type /start again or contact the administrator.
"""
        
        await update.message.reply_html(welcome_message)
        
    finally:
        session.close()
