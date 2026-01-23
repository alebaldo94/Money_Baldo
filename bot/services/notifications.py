"""Notification service."""

import logging
from telegram import Bot
from telegram.error import TelegramError
from bot.config import MASTER_TELEGRAM_ID

logger = logging.getLogger(__name__)


async def notify_master(bot: Bot, message: str) -> bool:
    """Send notification to Master.
    
    Args:
        bot: Telegram bot instance
        message: Message to send
    
    Returns:
        True if sent successfully, False otherwise
    """
    try:
        await bot.send_message(
            chat_id=MASTER_TELEGRAM_ID,
            text=message,
            parse_mode="HTML"
        )
        return True
    except TelegramError as e:
        logger.error(f"Error notifying master: {e}")
        return False


async def notify_user(bot: Bot, user_telegram_id: int, message: str) -> bool:
    """Send notification to a user.
    
    Args:
        bot: Telegram bot instance
        user_telegram_id: User's Telegram ID
        message: Message to send
    
    Returns:
        True if sent successfully, False otherwise
    """
    try:
        await bot.send_message(
            chat_id=user_telegram_id,
            text=message,
            parse_mode="HTML"
        )
        return True
    except TelegramError as e:
        logger.error(f"Error notifying user {user_telegram_id}: {e}")
        return False


async def notify_payment_received(bot: Bot, username: str | None, amount: float) -> bool:
    """Notify Master of new pending payment.
    
    Args:
        bot: Telegram bot instance
        username: User's username
        amount: Payment amount
    
    Returns:
        True if sent successfully, False otherwise
    """
    user_str = username if username else "Unknown user"
    message = f"""
<b>💳 New Payment Received</b>

<b>User:</b> {user_str}
<b>Amount:</b> €{amount:.2f}

Status: <i>Pending Approval</i>

Use /conferma or /rifiuta commands to manage this payment.
"""
    return await notify_master(bot, message.strip())


async def notify_payment_approved(bot: Bot, user_telegram_id: int, amount: float) -> bool:
    """Notify user of payment approval.
    
    Args:
        bot: Telegram bot instance
        user_telegram_id: User's Telegram ID
        amount: Payment amount
    
    Returns:
        True if sent successfully, False otherwise
    """
    message = f"""
<b>✅ Payment Approved</b>

Your payment of <b>€{amount:.2f}</b> has been approved.

Use /saldo to check your current balance.
"""
    return await notify_user(bot, user_telegram_id, message.strip())


async def notify_payment_rejected(bot: Bot, user_telegram_id: int, amount: float) -> bool:
    """Notify user of payment rejection.
    
    Args:
        bot: Telegram bot instance
        user_telegram_id: User's Telegram ID
        amount: Payment amount
    
    Returns:
        True if sent successfully, False otherwise
    """
    message = f"""
<b>❌ Payment Rejected</b>

Your payment of <b>€{amount:.2f}</b> has been rejected.

Please contact the administrator for more information.
"""
    return await notify_user(bot, user_telegram_id, message.strip())
