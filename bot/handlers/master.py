"""Master (admin) handlers for Money Baldo bot."""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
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
    set_spotify_cost,
    get_user_transactions,
    get_billing_day,
    set_billing_day,
    get_cost_per_person
)
from bot.models import User, Transaction, TransactionTypeEnum, TransactionStatusEnum, RoleEnum

logger = logging.getLogger(__name__)

# Conversation states
SET_COST_INPUT = 1
SET_DAY_INPUT = 2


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
    user = update.effective_user
    logger.info(f"CMD /utenti - User: {user.username} (ID: {user.id})")

    if not await check_master_access(update, context):
        logger.warning(f"ACCESS DENIED - /utenti - User: {user.username} (ID: {user.id})")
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
    user = update.effective_user
    logger.info(f"CMD /movimenti_all - User: {user.username} (ID: {user.id})")

    if not await check_master_access(update, context):
        logger.warning(f"ACCESS DENIED - /movimenti_all - User: {user.username} (ID: {user.id})")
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
    user = update.effective_user
    logger.info(f"CMD /conferma - User: {user.username} (ID: {user.id}) - Args: {context.args}")

    if not await check_master_access(update, context):
        logger.warning(f"ACCESS DENIED - /conferma - User: {user.username} (ID: {user.id})")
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
                        logger.info(f"PAYMENT APPROVED - Transaction ID: {transaction_id} - User: {transaction.user.username} - Amount: €{transaction.amount:.2f} - By: {user.username}")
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
    user = update.effective_user
    logger.info(f"CMD /rifiuta - User: {user.username} (ID: {user.id}) - Args: {context.args}")

    if not await check_master_access(update, context):
        logger.warning(f"ACCESS DENIED - /rifiuta - User: {user.username} (ID: {user.id})")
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
                logger.info(f"PAYMENT REJECTED - Transaction ID: {transaction_id} - User: {transaction.user.username} - Amount: €{transaction.amount:.2f} - By: {user.username}")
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
    user = update.effective_user
    logger.info(f"CMD /set_costo - User: {user.username} (ID: {user.id})")

    if not await check_master_access(update, context):
        logger.warning(f"ACCESS DENIED - /set_costo - User: {user.username} (ID: {user.id})")
        await update.message.reply_html("❌ <b>Access Denied</b>\n\nThis command is only available to administrators.")
        return ConversationHandler.END

    session = get_session()
    try:
        current_cost = get_spotify_cost(session)
        cost_per_person = get_cost_per_person(session)
    finally:
        session.close()

    message = f"""<b>💵 Imposta Costo Spotify Mensile</b>

Costo attuale: <b>€{current_cost:.2f}</b>
Costo per persona (÷6): <b>€{cost_per_person:.2f}</b>

Inserisci il nuovo costo mensile TOTALE (es. 17.99):

Usa /cancel per annullare."""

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
            cost_per_person = get_cost_per_person(session)
            user = update.effective_user
            logger.info(f"CONFIG UPDATED - spotify_monthly_cost = €{cost:.2f} (per person: €{cost_per_person:.2f}) - By: {user.username} (ID: {user.id})")
        finally:
            session.close()

        await update.message.reply_html(f"""<b>✅ Costo Aggiornato</b>

Nuovo costo mensile totale: <b>€{cost:.2f}</b>
Costo per persona (÷6): <b>€{cost_per_person:.2f}</b>

<i>Questa modifica si applicherà ai futuri addebiti.</i>""")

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


async def saldi_master(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mostra tabella saldi utenti per il Master."""
    user = update.effective_user
    logger.info(f"CMD /saldi_master - User: {user.username} (ID: {user.id})")

    if not await check_master_access(update, context):
        logger.warning(f"ACCESS DENIED - /saldi_master - User: {user.username} (ID: {user.id})")
        await update.message.reply_html("❌ <b>Accesso negato</b>\n\nSolo il Master può usare questo comando.")
        return

    session = get_session()
    try:
        balances = get_all_users_balances(session)
        # Filtra utenti senza transazioni e con telegram_id placeholder (negativi)
        balances = [b for b in balances if b["total_debits"] > 0 or b["total_payments"] > 0]

        msg = "<b>📊 TABELLA SALDI UTENTI</b>\n\n"
        msg += "<pre>"
        msg += f"{'Utente':<12} {'Versato':>10} {'Addebitato':>10} {'Saldo':>10}\n"
        msg += "-" * 44 + "\n"

        total_versato = 0
        total_addebitato = 0

        for b in sorted(balances, key=lambda x: x['username'] or 'ZZZ'):
            username = (b['username'] or 'N/A')[:12]
            versato = b['total_payments']
            addebitato = b['total_debits']
            saldo = versato - addebitato

            total_versato += versato
            total_addebitato += addebitato

            # Simbolo per saldo
            saldo_str = f"€{saldo:+.2f}" if saldo != 0 else "€0.00"

            msg += f"{username:<12} €{versato:>8.2f} €{addebitato:>8.2f} {saldo_str:>10}\n"

        msg += "-" * 44 + "\n"
        total_saldo = total_versato - total_addebitato
        msg += f"{'TOTALE':<12} €{total_versato:>8.2f} €{total_addebitato:>8.2f} €{total_saldo:+.2f}\n"
        msg += "</pre>"

        # Riepilogo debitori
        debitori = [b for b in balances if b["owes"] > 0]
        if debitori:
            msg += "\n<b>⚠️ Utenti a debito:</b>\n"
            for b in debitori:
                msg += f"• {b['username']}: <b>€{b['owes']:.2f}</b>\n"

        await update.message.reply_html(msg)
    finally:
        session.close()


async def movimenti_utente(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mostra lista utenti per selezionare e vedere i movimenti."""
    user = update.effective_user
    logger.info(f"CMD /movimenti_utente - User: {user.username} (ID: {user.id})")

    if not await check_master_access(update, context):
        logger.warning(f"ACCESS DENIED - /movimenti_utente - User: {user.username} (ID: {user.id})")
        await update.message.reply_html("❌ <b>Accesso negato</b>\n\nSolo il Master può usare questo comando.")
        return

    session = get_session()
    try:
        # Prendi tutti gli utenti con transazioni
        users = session.query(User).filter(User.role == RoleEnum.CLIENT).all()

        if not users:
            await update.message.reply_html("<b>Nessun utente trovato.</b>")
            return

        # Crea pulsanti inline per ogni utente
        keyboard = []
        for user in users:
            # Conta transazioni dell'utente
            trans_count = session.query(Transaction).filter(Transaction.user_id == user.id).count()
            if trans_count > 0:
                keyboard.append([InlineKeyboardButton(
                    f"{user.username} ({trans_count} mov.)",
                    callback_data=f"mov_user_{user.id}"
                )])

        if not keyboard:
            await update.message.reply_html("<b>Nessun utente con movimenti.</b>")
            return

        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_html(
            "<b>👤 Seleziona un utente per vedere i movimenti:</b>",
            reply_markup=reply_markup
        )
    finally:
        session.close()


async def movimenti_utente_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Callback per mostrare i movimenti di un utente selezionato."""
    query = update.callback_query
    await query.answer()

    # Estrai user_id dal callback_data
    user_id = int(query.data.replace("mov_user_", ""))
    caller = update.effective_user
    logger.info(f"CALLBACK mov_user_{user_id} - Called by: {caller.username} (ID: {caller.id})")

    session = get_session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            await query.edit_message_text("❌ Utente non trovato.")
            return

        # Prendi tutti i movimenti (non solo gli ultimi 10)
        transactions = session.query(Transaction).filter(
            Transaction.user_id == user.id
        ).order_by(Transaction.created_at.desc()).all()

        if not transactions:
            await query.edit_message_text(f"<b>{user.username}</b>\n\nNessun movimento trovato.", parse_mode="HTML")
            return

        msg = f"<b>📋 Movimenti di {user.username}</b>\n\n"

        tot_versamenti = 0
        tot_addebiti = 0

        for t in transactions:
            if t.type == TransactionTypeEnum.PAYMENT:
                type_emoji = "💳"
                tot_versamenti += t.amount
            else:
                type_emoji = "🔴"
                tot_addebiti += t.amount

            status_emoji = "✅" if t.status == TransactionStatusEnum.APPROVED else ("⏳" if t.status == TransactionStatusEnum.PENDING else "❌")

            data_str = t.created_at.strftime('%d/%m/%Y')
            msg += f"{type_emoji}{status_emoji} {data_str} - €{t.amount:.2f}\n"

        saldo = tot_versamenti - tot_addebiti
        msg += f"\n<b>Riepilogo:</b>\n"
        msg += f"Versamenti: €{tot_versamenti:.2f}\n"
        msg += f"Addebiti: €{tot_addebiti:.2f}\n"
        msg += f"<b>Saldo: €{saldo:+.2f}</b>"

        # Aggiungi pulsante per tornare alla lista
        keyboard = [[InlineKeyboardButton("◀️ Torna alla lista", callback_data="mov_back")]]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(msg, parse_mode="HTML", reply_markup=reply_markup)
    finally:
        session.close()


async def movimenti_back_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Callback per tornare alla lista utenti."""
    query = update.callback_query
    await query.answer()

    session = get_session()
    try:
        users = session.query(User).filter(User.role == RoleEnum.CLIENT).all()

        keyboard = []
        for user in users:
            trans_count = session.query(Transaction).filter(Transaction.user_id == user.id).count()
            if trans_count > 0:
                keyboard.append([InlineKeyboardButton(
                    f"{user.username} ({trans_count} mov.)",
                    callback_data=f"mov_user_{user.id}"
                )])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(
            "<b>👤 Seleziona un utente per vedere i movimenti:</b>",
            parse_mode="HTML",
            reply_markup=reply_markup
        )
    finally:
        session.close()


async def set_giorno_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /set_giorno command - Set billing day.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        Next conversation state
    """
    user = update.effective_user
    logger.info(f"CMD /set_giorno - User: {user.username} (ID: {user.id})")

    if not await check_master_access(update, context):
        logger.warning(f"ACCESS DENIED - /set_giorno - User: {user.username} (ID: {user.id})")
        await update.message.reply_html("❌ <b>Accesso negato</b>\n\nSolo il Master può usare questo comando.")
        return ConversationHandler.END

    session = get_session()
    try:
        current_day = get_billing_day(session)
    finally:
        session.close()

    message = f"""<b>📅 Imposta Giorno di Addebito</b>

Giorno attuale: <b>{current_day}</b> del mese

Inserisci il nuovo giorno di addebito (1-28):

Usa /cancel per annullare."""

    await update.message.reply_html(message)
    return SET_DAY_INPUT


async def set_giorno_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle day input.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        ConversationHandler.END
    """
    try:
        day = int(update.message.text)

        if day < 1 or day > 28:
            await update.message.reply_html("Il giorno deve essere compreso tra 1 e 28. Riprova:")
            return SET_DAY_INPUT

        # Save to database
        session = get_session()
        try:
            set_billing_day(session, day)
            user = update.effective_user
            logger.info(f"CONFIG UPDATED - billing_day = {day} - By: {user.username} (ID: {user.id})")
        finally:
            session.close()

        await update.message.reply_html(f"""<b>✅ Giorno Aggiornato</b>

Nuovo giorno di addebito: <b>{day}</b> del mese

<i>Gli addebiti verranno effettuati il giorno {day} di ogni mese.</i>""")

        return ConversationHandler.END

    except ValueError:
        await update.message.reply_html("Inserisci un numero valido (1-28):")
        return SET_DAY_INPUT


async def cancel_set_giorno(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel set_giorno conversation.

    Args:
        update: Telegram update
        context: Telegram context

    Returns:
        ConversationHandler.END
    """
    await update.message.reply_html("<b>Operazione annullata.</b>")
    return ConversationHandler.END
