"""Client handlers for Money Baldo bot."""

import logging
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler
from bot.database import get_session
from bot.services.auth import get_or_create_user
from bot.services.balance import get_user_balance, get_user_transactions, add_payment
from bot.models import TransactionTypeEnum, TransactionStatusEnum

logger = logging.getLogger(__name__)

# Conversation states for payment
PAYMENT_AMOUNT = 1
PAYMENT_IMAGE = 2
PAYMENT_CONFIRM = 3


async def saldo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /saldo command - Show user balance.

    Args:
        update: Telegram update
        context: Telegram context
    """
    user = update.effective_user
    logger.info(f"CMD /saldo - User: {user.username} (ID: {user.id})")
    session = get_session()
    from bot.config import SPOTIFY_MONTHLY_COST
    # Link di pagamento Spotify (ipotetico, da personalizzare)
    payment_link = "https://www.spotify.com/it/purchase/"  # Sostituire con link reale
    try:
        db_user = get_or_create_user(session, telegram_id=user.id, username=user.username)
        balance_info = get_user_balance(session, db_user)
        owes = balance_info["owes"]
        excess = balance_info["excess_paid"]
        lang = context.user_data.get("lang", "it")
        if lang == "it":
            if owes > 0:
                status = f"<b>Devi ancora pagare: €{owes:.2f}</b>"
            elif excess > 0:
                status = f"<b>Hai pagato troppo: €{excess:.2f}</b>"
            else:
                status = "<b>Il tuo saldo è in pari!</b>"
            message = f"""
<b>💰 Il tuo saldo</b>

{status}

<b>Dettagli:</b>
Addebiti totali: €{balance_info['total_debits']:.2f}
Pagamenti totali: €{balance_info['total_payments']:.2f}

<a href=\"{payment_link}\">Paga la quota Spotify mensile ({SPOTIFY_MONTHLY_COST:.2f}€)</a>

Usa /paga per inviare un pagamento o /movimenti per vedere la cronologia.
"""
        else:
            if owes > 0:
                status = f"<b>You owe: €{owes:.2f}</b>"
            elif excess > 0:
                status = f"<b>You've paid too much: €{excess:.2f}</b>"
            else:
                status = "<b>Your balance is settled!</b>"
            message = f"""
<b>💰 Your Balance</b>

{status}

<b>Details:</b>
Total charged: €{balance_info['total_debits']:.2f}
Total paid: €{balance_info['total_payments']:.2f}

<a href=\"{payment_link}\">Pay your monthly Spotify fee ({SPOTIFY_MONTHLY_COST:.2f}€)</a>

Use /paga to make a payment or /movimenti to see your transaction history.
"""
        await update.message.reply_html(message, disable_web_page_preview=True)
    finally:
        session.close()


async def movimenti(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /movimenti command - Show user transactions.

    Args:
        update: Telegram update
        context: Telegram context
    """
    user = update.effective_user
    logger.info(f"CMD /movimenti - User: {user.username} (ID: {user.id})")
    session = get_session()
    
    try:
        # Get or create user
        db_user = get_or_create_user(session, telegram_id=user.id, username=user.username)
        
        # Get transactions
        transactions = get_user_transactions(session, db_user, limit=20)
        
        if not transactions:
            await update.message.reply_html("<b>No transactions found.</b>")
            return
        
        # Format transactions
        message = "<b>📋 Your Transactions</b>\n\n"
        
        for t in transactions:
            type_emoji = "💳" if t.type == TransactionTypeEnum.PAYMENT else "🔴"
            status_emoji = "✅" if t.status == TransactionStatusEnum.APPROVED else ("⏳" if t.status == TransactionStatusEnum.PENDING else "❌")
            
            message += f"{type_emoji} {status_emoji} {t.created_at.strftime('%d/%m/%Y %H:%M')}\n"
            message += f"   {t.type.value}: €{t.amount:.2f}\n"
            
            if t.description:
                message += f"   Note: {t.description}\n"
            
            message += "\n"
        
        await update.message.reply_html(message)
        
    finally:
        session.close()


async def paga_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /paga command - Start payment process.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        Next conversation state
    """
    user = update.effective_user
    logger.info(f"CMD /paga - User: {user.username} (ID: {user.id}) - Started payment process")
    message = """
<b>💳 Payment Process</b>

Please enter the payment amount (in euros, e.g., 10.50):
"""
    
    await update.message.reply_html(message)
    return PAYMENT_AMOUNT


async def paga_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle amount input in payment process.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        Next conversation state
    """
    user = update.effective_user
    try:
        amount = float(update.message.text)
        logger.info(f"PAYMENT - User: {user.username} (ID: {user.id}) - Amount entered: €{amount:.2f}")

        if amount <= 0:
            await update.message.reply_html("Amount must be greater than 0. Please try again:")
            return PAYMENT_AMOUNT
        
        # Store amount in context
        context.user_data["payment_amount"] = amount
        
        message = f"""
<b>Payment Amount Confirmed</b>

Amount: €{amount:.2f}

Now, please upload a screenshot or receipt as proof of payment.
Send an image file (JPG, PNG, or GIF):
"""
        
        await update.message.reply_html(message)
        return PAYMENT_IMAGE
        
    except ValueError:
        await update.message.reply_html("Invalid amount. Please enter a valid number (e.g., 10.50):")
        return PAYMENT_AMOUNT


async def paga_image(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle image upload in payment process.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        Next conversation state
    """
    from bot.config import ALLOWED_EXTENSIONS, MAX_FILE_SIZE, UPLOAD_DIR
    import os
    from datetime import datetime

    user = update.effective_user

    # Check if message contains photo
    if not update.message.photo:
        logger.warning(f"PAYMENT - User: {user.username} (ID: {user.id}) - Invalid image format")
        await update.message.reply_html("Please send an image file. Supported formats: JPG, PNG, GIF")
        return PAYMENT_IMAGE
    
    try:
        # Get the largest photo
        photo = update.message.photo[-1]
        file = await photo.get_file()
        
        # Check file size
        if file.file_size > MAX_FILE_SIZE:
            await update.message.reply_html(f"File size exceeds {MAX_FILE_SIZE / 1024 / 1024:.0f} MB limit. Please use a smaller image.")
            return PAYMENT_IMAGE
        
        # Create filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"payment_{user.id}_{timestamp}.jpg"
        filepath = os.path.join(UPLOAD_DIR, filename)
        
        # Download and save image
        await file.download_to_drive(filepath)
        logger.info(f"PAYMENT - User: {user.username} (ID: {user.id}) - Image uploaded: {filename}")

        # Store image path in context
        context.user_data["payment_image"] = filepath
        
        # Show confirmation
        amount = context.user_data["payment_amount"]
        message = f"""
<b>✅ Image Uploaded</b>

<b>Payment Details:</b>
Amount: €{amount:.2f}
Receipt: ✅ Uploaded

Please confirm this payment or type /cancel to cancel:
"""
        
        await update.message.reply_html(message)
        return PAYMENT_CONFIRM
        
    except Exception as e:
        await update.message.reply_html(f"Error uploading image. Please try again.")
        return PAYMENT_IMAGE


async def paga_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle confirmation of payment.
    
    Args:
        update: Telegram update
        context: Telegram context
    
    Returns:
        ConversationHandler.END
    """
    user_input = update.message.text.lower()
    
    if user_input in ["/cancel", "cancel"]:
        await update.message.reply_html("<b>Payment cancelled.</b>\n\nUse /paga to start over.")
        return ConversationHandler.END
    
    user = update.effective_user
    session = get_session()
    
    try:
        # Get or create user
        db_user = get_or_create_user(session, telegram_id=user.id, username=user.username)
        
        # Get payment details from context
        amount = context.user_data.get("payment_amount")
        image_path = context.user_data.get("payment_image")
        
        if not amount:
            await update.message.reply_html("Error: Payment data not found. Please start again with /paga")
            return ConversationHandler.END
        
        # Add payment to database
        transaction = add_payment(
            session,
            db_user,
            amount,
            description="User submitted payment",
            image_path=image_path
        )
        logger.info(f"PAYMENT SUBMITTED - User: {user.username} (ID: {user.id}) - Amount: €{amount:.2f} - Transaction ID: {transaction.id}")

        # Notify master
        from bot.services.notifications import notify_payment_received
        master_notified = await notify_payment_received(context.bot, user.username, amount)
        
        message = f"""
<b>💳 Payment Submitted</b>

Your payment of <b>€{amount:.2f}</b> has been submitted for approval.

Status: <i>Pending Approval</i> ⏳

The administrator will review and approve/reject your payment.

Use /saldo to check your balance.
"""
        
        await update.message.reply_html(message)
        
        # Clear context
        context.user_data.clear()
        
        return ConversationHandler.END
        
    finally:
        session.close()


async def cancel_payment(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel payment process.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        ConversationHandler.END
    """
    user = update.effective_user
    logger.info(f"PAYMENT CANCELLED - User: {user.username} (ID: {user.id})")
    await update.message.reply_html("<b>Payment process cancelled.</b>\n\nUse /paga to start a new payment.")
    return ConversationHandler.END
