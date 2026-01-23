"""Start handler for Money Baldo bot."""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from bot.database import get_session
from bot.services.auth import get_or_create_user, is_master
from bot.services.balance import (
    get_user_balance,
    get_user_transactions,
    get_all_users_balances,
    get_pending_payments,
    get_spotify_cost
)
from bot.services.buttons import get_main_menu_keyboard, get_language_keyboard
from bot.models import User, Transaction, TransactionTypeEnum, TransactionStatusEnum, RoleEnum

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
    """Handle main menu button callbacks (client actions)."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = context.user_data.get("lang", "it")

    logger.info(f"MENU CALLBACK - User: {user.username} (ID: {user.id}) - Action: {query.data}")

    if query.data == "saldo":
        session = get_session()
        try:
            db_user = get_or_create_user(session, telegram_id=user.id, username=user.username)
            balance_info = get_user_balance(session, db_user)
            owes = balance_info["owes"]
            excess = balance_info["excess_paid"]

            if lang == "it":
                if owes > 0:
                    status = f"<b>Devi ancora pagare: €{owes:.2f}</b>"
                elif excess > 0:
                    status = f"<b>Hai pagato in eccesso: €{excess:.2f}</b>"
                else:
                    status = "<b>Il tuo saldo è in pari!</b>"
                message = f"""<b>💰 Il tuo saldo</b>

{status}

Addebiti totali: €{balance_info['total_debits']:.2f}
Pagamenti totali: €{balance_info['total_payments']:.2f}

Usa /paga per inviare un pagamento."""
            else:
                if owes > 0:
                    status = f"<b>You owe: €{owes:.2f}</b>"
                elif excess > 0:
                    status = f"<b>You've overpaid: €{excess:.2f}</b>"
                else:
                    status = "<b>Your balance is settled!</b>"
                message = f"""<b>💰 Your Balance</b>

{status}

Total debits: €{balance_info['total_debits']:.2f}
Total payments: €{balance_info['total_payments']:.2f}

Use /paga to submit a payment."""

            logger.info(f"SALDO SHOWN - User: {user.username} (ID: {user.id}) - Owes: €{owes:.2f}, Excess: €{excess:.2f}")
            await query.edit_message_text(message, parse_mode="HTML")
        finally:
            session.close()

    elif query.data == "movimenti":
        session = get_session()
        try:
            db_user = get_or_create_user(session, telegram_id=user.id, username=user.username)
            transactions = get_user_transactions(session, db_user, limit=20)

            if not transactions:
                if lang == "it":
                    await query.edit_message_text("<b>Nessun movimento trovato.</b>", parse_mode="HTML")
                else:
                    await query.edit_message_text("<b>No transactions found.</b>", parse_mode="HTML")
                return

            if lang == "it":
                message = "<b>📋 I tuoi movimenti</b>\n\n"
            else:
                message = "<b>📋 Your Transactions</b>\n\n"

            for t in transactions:
                type_emoji = "💳" if t.type == TransactionTypeEnum.PAYMENT else "🔴"
                status_emoji = "✅" if t.status == TransactionStatusEnum.APPROVED else ("⏳" if t.status == TransactionStatusEnum.PENDING else "❌")
                message += f"{type_emoji}{status_emoji} {t.created_at.strftime('%d/%m/%Y')} - €{t.amount:.2f}\n"

            logger.info(f"MOVIMENTI SHOWN - User: {user.username} (ID: {user.id}) - Count: {len(transactions)}")
            await query.edit_message_text(message, parse_mode="HTML")
        finally:
            session.close()

    elif query.data == "paga":
        if lang == "it":
            await query.edit_message_text("Per inviare un pagamento, usa il comando /paga")
        else:
            await query.edit_message_text("To submit a payment, use the /paga command")


async def master_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle master menu button callbacks."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    lang = context.user_data.get("lang", "it")

    logger.info(f"MASTER CALLBACK - User: {user.username} (ID: {user.id}) - Action: {query.data}")

    session = get_session()
    try:
        db_user = get_or_create_user(session, telegram_id=user.id, username=user.username)
        if not is_master(db_user):
            logger.warning(f"ACCESS DENIED - Master callback - User: {user.username} (ID: {user.id})")
            await query.edit_message_text("❌ Accesso negato.")
            return

        if query.data == "master_saldi":
            # Tabella saldi
            balances = get_all_users_balances(session)
            balances = [b for b in balances if b["total_debits"] > 0 or b["total_payments"] > 0]

            msg = "<b>📊 TABELLA SALDI UTENTI</b>\n\n"
            msg += "<pre>"
            msg += f"{'Utente':<12} {'Versato':>10} {'Addebiti':>10} {'Saldo':>10}\n"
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
                saldo_str = f"€{saldo:+.2f}" if saldo != 0 else "€0.00"
                msg += f"{username:<12} €{versato:>8.2f} €{addebitato:>8.2f} {saldo_str:>10}\n"

            msg += "-" * 44 + "\n"
            total_saldo = total_versato - total_addebitato
            msg += f"{'TOTALE':<12} €{total_versato:>8.2f} €{total_addebitato:>8.2f} €{total_saldo:+.2f}\n"
            msg += "</pre>"

            debitori = [b for b in balances if b["owes"] > 0]
            if debitori:
                msg += "\n<b>⚠️ Utenti a debito:</b>\n"
                for b in debitori:
                    msg += f"• {b['username']}: <b>€{b['owes']:.2f}</b>\n"

            logger.info(f"MASTER SALDI SHOWN - By: {user.username} (ID: {user.id})")
            await query.edit_message_text(msg, parse_mode="HTML")

        elif query.data == "master_movimenti":
            # Lista utenti per vedere movimenti
            users = session.query(User).filter(User.role == RoleEnum.CLIENT).all()

            keyboard = []
            for u in users:
                trans_count = session.query(Transaction).filter(Transaction.user_id == u.id).count()
                if trans_count > 0:
                    keyboard.append([InlineKeyboardButton(
                        f"{u.username} ({trans_count} mov.)",
                        callback_data=f"mov_user_{u.id}"
                    )])

            if not keyboard:
                await query.edit_message_text("<b>Nessun utente con movimenti.</b>", parse_mode="HTML")
                return

            keyboard.append([InlineKeyboardButton("◀️ Menu", callback_data="back_to_menu")])
            reply_markup = InlineKeyboardMarkup(keyboard)

            logger.info(f"MASTER MOVIMENTI LIST - By: {user.username} (ID: {user.id})")
            await query.edit_message_text(
                "<b>👤 Seleziona un utente per vedere i movimenti:</b>",
                parse_mode="HTML",
                reply_markup=reply_markup
            )

        elif query.data == "master_conferma":
            # Pagamenti in attesa
            pending = get_pending_payments(session)

            if not pending:
                await query.edit_message_text("<b>✅ Nessun pagamento in attesa.</b>", parse_mode="HTML")
                return

            msg = "<b>⏳ Pagamenti da confermare</b>\n\n"
            for p in pending:
                msg += f"ID: <code>{p['id']}</code>\n"
                msg += f"Utente: <b>{p['username']}</b>\n"
                msg += f"Importo: €{p['amount']:.2f}\n"
                msg += f"Data: {p['created_at'].strftime('%d/%m/%Y %H:%M')}\n\n"

            msg += "Per approvare: <code>/conferma ID</code>\n"
            msg += "Per rifiutare: <code>/rifiuta ID</code>"

            logger.info(f"MASTER PENDING SHOWN - By: {user.username} (ID: {user.id}) - Count: {len(pending)}")
            await query.edit_message_text(msg, parse_mode="HTML")

        elif query.data == "master_utenti":
            # Lista utenti
            users = session.query(User).order_by(User.created_at.desc()).all()

            msg = "<b>👥 Utenti registrati</b>\n\n"
            for u in users:
                role_emoji = "🔑" if u.role == RoleEnum.MASTER else "👤"
                msg += f"{role_emoji} <b>{u.username or 'Sconosciuto'}</b>\n"
                msg += f"   ID: {u.telegram_id}\n"
                msg += f"   Ruolo: {u.role.value}\n\n"

            logger.info(f"MASTER USERS SHOWN - By: {user.username} (ID: {user.id}) - Count: {len(users)}")
            await query.edit_message_text(msg, parse_mode="HTML")

        elif query.data == "master_costo":
            # Mostra costo attuale
            current_cost = get_spotify_cost(session)
            msg = f"""<b>💵 Costo Spotify mensile</b>

Costo attuale: <b>€{current_cost:.2f}</b>

Per modificare usa: <code>/set_costo</code>"""

            logger.info(f"MASTER COST SHOWN - By: {user.username} (ID: {user.id}) - Cost: €{current_cost:.2f}")
            await query.edit_message_text(msg, parse_mode="HTML")

        elif query.data == "back_to_menu":
            # Torna al menu master
            if lang == "it":
                welcome = "<b>Menu Amministratore</b>\n\nSeleziona un'opzione:"
            else:
                welcome = "<b>Administrator Menu</b>\n\nSelect an option:"

            await query.edit_message_text(
                welcome,
                parse_mode="HTML",
                reply_markup=get_main_menu_keyboard(lang, is_master=True)
            )

    finally:
        session.close()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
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
            welcome_message = f"""<b>Benvenuto su Money Baldo!</b>

Il tuo ruolo: <b>{role_str}</b>

Seleziona un'opzione dal menu:"""
        else:
            role_str = "Administrator" if is_admin else "User"
            welcome_message = f"""<b>Welcome to Money Baldo!</b>

Your role: <b>{role_str}</b>

Select an option from the menu:"""

        await update.message.reply_html(
            welcome_message,
            reply_markup=get_main_menu_keyboard(lang, is_master=is_admin)
        )
    finally:
        session.close()
