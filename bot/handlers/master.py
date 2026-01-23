async def saldi_master(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mostra tabella saldi utenti per il Master."""
    if not await check_master_access(update, context):
        await update.message.reply_html("❌ <b>Accesso negato</b>\n\nSolo il Master può usare questo comando.")
        return
    session = get_session()
    try:
        balances = get_all_users_balances(session)
        lang = context.user_data.get("lang", "it")
        debitori = [b for b in balances if b["owes"] > 0]
        pari_credito = [b for b in balances if b["owes"] == 0]
        if lang == "it":
            msg = "<b>💸 Utenti a debito</b>\n<table border='1'><tr><th>Utente</th><th>Saldo</th></tr>"
            for b in debitori:
                msg += f"<tr><td>{b['username'] or 'Sconosciuto'}</td><td>€{b['owes']:.2f}</td></tr>"
            msg += "</table>"
            msg += "\n\n<b>✅ Utenti in pari o credito</b>\n<table border='1'><tr><th>Utente</th><th>Saldo</th></tr>"
            for b in pari_credito:
                saldo = b['excess_paid'] if b['excess_paid'] > 0 else 0
                msg += f"<tr><td>{b['username'] or 'Sconosciuto'}</td><td>€{saldo:.2f}</td></tr>"
            msg += "</table>"
        else:
            msg = "<b>💸 Users in debt</b>\n<table border='1'><tr><th>User</th><th>Balance</th></tr>"
            for b in debitori:
                msg += f"<tr><td>{b['username'] or 'Unknown'}</td><td>€{b['owes']:.2f}</td></tr>"
            msg += "</table>"
            msg += "\n\n<b>✅ Users settled or in credit</b>\n<table border='1'><tr><th>User</th><th>Balance</th></tr>"
            for b in pari_credito:
                saldo = b['excess_paid'] if b['excess_paid'] > 0 else 0
                msg += f"<tr><td>{b['username'] or 'Unknown'}</td><td>€{saldo:.2f}</td></tr>"
            msg += "</table>"
        await update.message.reply_html(msg, disable_web_page_preview=True)
    finally:
        session.close()
"""Master (admin) handlers for Money Baldo bot."""

from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler
from sqlalchemy import func
from bot.database import get_session
from bot.services.auth import get_or_create_user, is_master
from bot.services.balance import (
    get_all_users_balances,
    get_pending_payments,
    approve_transaction,
    reject_transaction,
    get_spotify_cost,
    set_spotify_cost
)
from bot.models import User, TransactionTypeEnum

# Conversation states
SET_COST_INPUT = 1


async def check_master_access(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Check if user has master access.
    
    Args:
        update: Telegram update
        context: Telegram context
    
    Returns:
        True if user is master, False otherwise
    """
    user = update.effective_user
    session = get_session()
    
    try:
        db_user = get_or_create_user(session, telegram_id=user.id, username=user.username)
        return is_master(db_user)
    finally:
        session.close()


async def utenti(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /utenti command - List all users.
    
    Args:
        update: Telegram update
        context: Telegram context
    """
    if not await check_master_access(update, context):
        await update.message.reply_html("❌ <b>Access Denied</b>\n\nThis command is only available to administrators.")
        return
    
    session = get_session()
    
    try:
        users = session.query(User).order_by(User.created_at.desc()).all()
        
        if not users:
            await update.message.reply_html("<b>No users found.</b>")
            return
        
        message = "<b>👥 Registered Users</b>\n\n"
        
        for u in users:
            role_emoji = "🔑" if u.role.value == "MASTER" else "👤"
            message += f"{role_emoji} <b>{u.username or 'Unknown'}</b> (ID: {u.telegram_id})\n"
            message += f"   Role: {u.role.value}\n"
            message += f"   Joined: {u.created_at.strftime('%d/%m/%Y')}\n\n"
        
        await update.message.reply_html(message)
        
    finally:
        session.close()


async def movimenti_all(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /movimenti_all command - List all transactions.
    
    Args:
        update: Telegram update
        context: Telegram context
    """
    if not await check_master_access(update, context):
        await update.message.reply_html("❌ <b>Access Denied</b>\n\nThis command is only available to administrators.")
        return
    
    session = get_session()
    
    try:
        balances = get_all_users_balances(session)
        
        message = "<b>📊 All User Balances</b>\n\n"
        
        total_owed = 0
        total_excess = 0
        
        for balance in balances:
            username = balance["username"] or "Unknown"
            message += f"<b>{username}</b>\n"
            
            if balance["owes"] > 0:
                message += f"   Owes: €{balance['owes']:.2f}\n"
                total_owed += balance['owes']
            elif balance["excess_paid"] > 0:
                message += f"   Excess paid: €{balance['excess_paid']:.2f}\n"
                total_excess += balance['excess_paid']
            else:
                message += f"   Settled\n"
            
            message += f"   Debits: €{balance['total_debits']:.2f} | Payments: €{balance['total_payments']:.2f}\n\n"
        
        message += f"\n<b>Summary:</b>\n"
        message += f"Total owed by users: €{total_owed:.2f}\n"
        message += f"Total excess paid: €{total_excess:.2f}\n"
        
        await update.message.reply_html(message)
        
    finally:
        session.close()


async def conferma(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /conferma command - Approve a pending payment.
    
    Args:
        update: Telegram update
        context: Telegram context
    """
    if not await check_master_access(update, context):
        await update.message.reply_html("❌ <b>Access Denied</b>\n\nThis command is only available to administrators.")
        return
    
    # Show pending payments
    session = get_session()
    
    try:
        pending = get_pending_payments(session)
        
        if not pending:
            await update.message.reply_html("<b>No pending payments.</b>")
            return
        
        message = "<b>⏳ Pending Payments to Approve</b>\n\n"
        
        for p in pending:
            username = p["username"] or "Unknown"
            message += f"ID: <code>{p['id']}</code>\n"
            message += f"User: <b>{username}</b>\n"
            message += f"Amount: €{p['amount']:.2f}\n"
            message += f"Date: {p['created_at'].strftime('%d/%m/%Y %H:%M')}\n"
            
            if p['description']:
                message += f"Note: {p['description']}\n"
            
            message += f"Image: {'✅' if p['image_path'] else '❌'}\n\n"
        
        message += "\nTo approve: <code>/conferma ID</code>\n"
        message += "To reject: <code>/rifiuta ID</code>"
        
        await update.message.reply_html(message)
        
        # Check if ID was provided in command
        if context.args:
            try:
                transaction_id = int(context.args[0])
                session_inner = get_session()
                
                try:
                    transaction = approve_transaction(session_inner, transaction_id)
                    
                    if transaction:
                        # Notify user
                        from bot.services.notifications import notify_payment_approved
                        await notify_payment_approved(context.bot, transaction.user.telegram_id, transaction.amount)
                        
                        await update.message.reply_html(f"✅ <b>Payment #{transaction_id} approved!</b>")
                    else:
                        await update.message.reply_html(f"❌ Payment not found or already processed.")
                finally:
                    session_inner.close()
                    
            except ValueError:
                await update.message.reply_html("Invalid transaction ID.")
        
    finally:
        session.close()


async def rifiuta(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /rifiuta command - Reject a pending payment.
    
    Args:
        update: Telegram update
        context: Telegram context
    """
    if not await check_master_access(update, context):
        await update.message.reply_html("❌ <b>Access Denied</b>\n\nThis command is only available to administrators.")
        return
    
    if not context.args:
        await update.message.reply_html("Usage: <code>/rifiuta ID</code>")
        return
    
    try:
        transaction_id = int(context.args[0])
        session = get_session()
        
        try:
            transaction = reject_transaction(session, transaction_id)
            
            if transaction:
                # Notify user
                from bot.services.notifications import notify_payment_rejected
                await notify_payment_rejected(context.bot, transaction.user.telegram_id, transaction.amount)
                
                await update.message.reply_html(f"❌ <b>Payment #{transaction_id} rejected.</b>\n\nUser has been notified.")
            else:
                await update.message.reply_html(f"Payment not found or already processed.")
        finally:
            session.close()
            
    except ValueError:
        await update.message.reply_html("Invalid transaction ID. Usage: <code>/rifiuta ID</code>")


async def set_costo_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /set_costo command - Set monthly Spotify cost.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        Next conversation state
    """
    if not await check_master_access(update, context):
        await update.message.reply_html("❌ <b>Access Denied</b>\n\nThis command is only available to administrators.")
        return ConversationHandler.END

    session = get_session()
    try:
        current_cost = get_spotify_cost(session)
    finally:
        session.close()

    message = f"""
<b>💵 Set Spotify Monthly Cost</b>

Current cost: €{current_cost:.2f}

Please enter the new monthly cost (e.g., 13.99):

Use /cancel to abort.
"""

    await update.message.reply_html(message)
    return SET_COST_INPUT


async def set_costo_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle cost input.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        ConversationHandler.END
    """
    try:
        cost = float(update.message.text)

        if cost <= 0:
            await update.message.reply_html("Cost must be greater than 0. Please try again:")
            return SET_COST_INPUT

        if cost > 1000:
            await update.message.reply_html("Cost seems too high (max €1000). Please enter a valid amount:")
            return SET_COST_INPUT

        # Save to database
        session = get_session()
        try:
            set_spotify_cost(session, cost)
        finally:
            session.close()

        await update.message.reply_html(f"""
<b>✅ Cost Updated</b>

New monthly Spotify cost: <b>€{cost:.2f}</b>

<i>This change will apply to future debits.</i>
""")

        return ConversationHandler.END

    except ValueError:
        await update.message.reply_html("Invalid amount. Please enter a valid number (e.g., 13.99):")
        return SET_COST_INPUT


async def cancel_set_costo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel set_costo conversation.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        ConversationHandler.END
    """
    await update.message.reply_html("<b>Operation cancelled.</b>")
    return ConversationHandler.END
