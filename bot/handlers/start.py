"""Start handler for Money Baldo bot."""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from bot.database import get_session
from bot.config import MASTER_TELEGRAM_ID
from bot.services.auth import (
    get_or_create_user,
    is_master,
    is_new_user,
    get_unassociated_users,
    associate_user,
    get_user_by_telegram_id
)
from bot.services.balance import (
    get_user_balance,
    get_user_transactions,
    get_all_users_balances,
    get_pending_payments,
    get_spotify_cost,
    get_billing_day,
    get_cost_per_person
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

    elif query.data == "request_association":
        # Invia richiesta di associazione al master
        logger.info(f"ASSOCIATION REQUEST - User: {user.username} (ID: {user.id})")

        session = get_session()
        try:
            # Trova utenti non associati (con telegram_id negativo)
            unassociated = get_unassociated_users(session)

            if not unassociated:
                if lang == "it":
                    await query.edit_message_text(
                        "<b>❌ Nessun utente disponibile per l'associazione.</b>\n\n"
                        "Contatta l'amministratore.",
                        parse_mode="HTML"
                    )
                else:
                    await query.edit_message_text(
                        "<b>❌ No users available for association.</b>\n\n"
                        "Contact the administrator.",
                        parse_mode="HTML"
                    )
                return

            # Crea pulsanti per il master con gli utenti da associare
            keyboard = []
            for u in unassociated:
                keyboard.append([InlineKeyboardButton(
                    f"{u.username}",
                    callback_data=f"assoc_{u.id}_{user.id}"
                )])
            keyboard.append([InlineKeyboardButton("❌ Annulla", callback_data="assoc_cancel")])

            # Invia messaggio al master
            try:
                await context.bot.send_message(
                    chat_id=MASTER_TELEGRAM_ID,
                    text=f"<b>🔔 Richiesta di associazione</b>\n\n"
                         f"Utente: <b>@{user.username or 'Sconosciuto'}</b>\n"
                         f"Telegram ID: <code>{user.id}</code>\n\n"
                         f"Seleziona l'utente da associare:",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
                logger.info(f"ASSOCIATION REQUEST SENT TO MASTER - For user: {user.username} (ID: {user.id})")

                if lang == "it":
                    await query.edit_message_text(
                        "<b>✅ Richiesta inviata!</b>\n\n"
                        "L'amministratore riceverà la tua richiesta e ti assocerà al tuo account.\n"
                        "Riceverai una notifica quando l'associazione sarà completata.",
                        parse_mode="HTML"
                    )
                else:
                    await query.edit_message_text(
                        "<b>✅ Request sent!</b>\n\n"
                        "The administrator will receive your request and associate you with your account.\n"
                        "You will receive a notification when the association is complete.",
                        parse_mode="HTML"
                    )
            except Exception as e:
                logger.error(f"Failed to send association request to master: {e}")
                await query.edit_message_text("❌ Errore nell'invio della richiesta.", parse_mode="HTML")
        finally:
            session.close()


async def association_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle user association callbacks (master only)."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user

    logger.info(f"ASSOCIATION CALLBACK - User: {user.username} (ID: {user.id}) - Data: {query.data}")

    # Verifica che sia il master
    if user.id != MASTER_TELEGRAM_ID:
        logger.warning(f"ACCESS DENIED - Association callback - User: {user.username} (ID: {user.id})")
        await query.edit_message_text("❌ Accesso negato.")
        return

    if query.data == "assoc_cancel":
        await query.edit_message_text("❌ Associazione annullata.")
        return

    # Estrai user_id e new_telegram_id da callback_data: assoc_{user_id}_{new_telegram_id}
    try:
        parts = query.data.split("_")
        db_user_id = int(parts[1])
        new_telegram_id = int(parts[2])
    except (IndexError, ValueError):
        await query.edit_message_text("❌ Errore nei dati.")
        return

    session = get_session()
    try:
        # Esegui l'associazione
        associated_user = associate_user(session, db_user_id, new_telegram_id)

        if associated_user:
            logger.info(f"USER ASSOCIATED - {associated_user.username} now has telegram_id: {new_telegram_id}")

            await query.edit_message_text(
                f"<b>✅ Associazione completata!</b>\n\n"
                f"Utente <b>{associated_user.username}</b> associato a Telegram ID <code>{new_telegram_id}</code>",
                parse_mode="HTML"
            )

            # Notifica l'utente
            try:
                await context.bot.send_message(
                    chat_id=new_telegram_id,
                    text=f"<b>✅ Account associato!</b>\n\n"
                         f"Sei stato associato all'account <b>{associated_user.username}</b>.\n\n"
                         f"Ora puoi usare /start per accedere al menu.",
                    parse_mode="HTML"
                )
                logger.info(f"ASSOCIATION NOTIFICATION SENT - To user: {new_telegram_id}")
            except Exception as e:
                logger.error(f"Failed to notify user of association: {e}")
        else:
            await query.edit_message_text("❌ Utente non trovato.")
    finally:
        session.close()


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

            keyboard = [[InlineKeyboardButton("◀️ Menu", callback_data="back_to_menu")]]
            logger.info(f"MASTER SALDI SHOWN - By: {user.username} (ID: {user.id})")
            await query.edit_message_text(msg, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))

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
                keyboard = [[InlineKeyboardButton("◀️ Menu", callback_data="back_to_menu")]]
                await query.edit_message_text(
                    "<b>✅ Nessun pagamento in attesa.</b>",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
                return

            msg = "<b>⏳ Pagamenti da confermare</b>\n\n"
            for p in pending:
                msg += f"ID: <code>{p['id']}</code>\n"
                msg += f"Utente: <b>{p['username']}</b>\n"
                msg += f"Importo: €{p['amount']:.2f}\n"
                msg += f"Data: {p['created_at'].strftime('%d/%m/%Y %H:%M')}\n\n"

            msg += "Per approvare: <code>/conferma ID</code>\n"
            msg += "Per rifiutare: <code>/rifiuta ID</code>"

            keyboard = [[InlineKeyboardButton("◀️ Menu", callback_data="back_to_menu")]]
            logger.info(f"MASTER PENDING SHOWN - By: {user.username} (ID: {user.id}) - Count: {len(pending)}")
            await query.edit_message_text(msg, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))

        elif query.data == "master_utenti":
            # Lista utenti
            users = session.query(User).order_by(User.created_at.desc()).all()

            msg = "<b>👥 Utenti registrati</b>\n\n"
            for u in users:
                role_emoji = "🔑" if u.role == RoleEnum.MASTER else "👤"
                status = "⚠️ Non associato" if u.telegram_id < 0 else ""
                msg += f"{role_emoji} <b>{u.username or 'Sconosciuto'}</b> {status}\n"
                msg += f"   ID: <code>{u.telegram_id}</code>\n\n"

            keyboard = [[InlineKeyboardButton("◀️ Menu", callback_data="back_to_menu")]]
            logger.info(f"MASTER USERS SHOWN - By: {user.username} (ID: {user.id}) - Count: {len(users)}")
            await query.edit_message_text(msg, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))

        elif query.data == "master_costo":
            # Mostra costo attuale con dettagli
            total_cost = get_spotify_cost(session)
            cost_per_person = get_cost_per_person(session)
            billing_day = get_billing_day(session)

            msg = f"""<b>💵 Impostazioni Spotify</b>

<b>Costo totale mensile:</b> €{total_cost:.2f}
<b>Costo per persona (÷6):</b> €{cost_per_person:.2f}
<b>Giorno di addebito:</b> {billing_day} del mese

Per modificare:
• Costo: <code>/set_costo</code>
• Giorno: <code>/set_giorno</code>"""

            keyboard = [[InlineKeyboardButton("◀️ Menu", callback_data="back_to_menu")]]
            logger.info(f"MASTER COST SHOWN - By: {user.username} (ID: {user.id}) - Cost: €{total_cost:.2f}")
            await query.edit_message_text(msg, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))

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
        # Selezione lingua prima di tutto
        lang = context.user_data.get("lang")
        if not lang:
            logger.info(f"LANGUAGE PROMPT - User: {user.username} (ID: {user.id})")
            await update.message.reply_text(
                "Seleziona la lingua / Select your language:",
                reply_markup=get_language_keyboard()
            )
            return

        # Controlla se l'utente è nuovo (telegram_id non nel database)
        existing_user = get_user_by_telegram_id(session, user.id)

        if existing_user is None and user.id != MASTER_TELEGRAM_ID:
            # Utente nuovo - mostra opzione per richiedere associazione
            logger.info(f"NEW USER DETECTED - User: {user.username} (ID: {user.id})")

            if lang == "it":
                message = """<b>👋 Benvenuto su Money Baldo!</b>

Il tuo account Telegram non è ancora associato a un utente nel sistema.

Se fai parte del gruppo Spotify, richiedi l'associazione al tuo account."""
                button_text = "🔗 Richiedi associazione"
            else:
                message = """<b>👋 Welcome to Money Baldo!</b>

Your Telegram account is not yet associated with a user in the system.

If you're part of the Spotify group, request association to your account."""
                button_text = "🔗 Request association"

            keyboard = [[InlineKeyboardButton(button_text, callback_data="request_association")]]
            await update.message.reply_html(message, reply_markup=InlineKeyboardMarkup(keyboard))
            return

        # Utente esistente o master - procedi normalmente
        db_user = get_or_create_user(session, telegram_id=user.id, username=user.username)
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
