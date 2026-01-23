"""Gestione dei pulsanti inline per Money Baldo bot."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def get_main_menu_keyboard(lang="it", is_master=False):
    """Ritorna la tastiera del menu principale."""
    if is_master:
        return get_master_menu_keyboard(lang)
    else:
        return get_client_menu_keyboard(lang)


def get_client_menu_keyboard(lang="it"):
    """Menu per utenti client."""
    if lang == "it":
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("💰 Saldo", callback_data="saldo")],
            [InlineKeyboardButton("📜 Movimenti", callback_data="movimenti")],
            [InlineKeyboardButton("💸 Paga", callback_data="paga")],
        ])
    else:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("💰 Balance", callback_data="saldo")],
            [InlineKeyboardButton("📜 Transactions", callback_data="movimenti")],
            [InlineKeyboardButton("💸 Pay", callback_data="paga")],
        ])


def get_master_menu_keyboard(lang="it"):
    """Menu per il Master con tutti i comandi admin."""
    if lang == "it":
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("📊 Tabella Saldi", callback_data="master_saldi")],
            [InlineKeyboardButton("👤 Movimenti Utente", callback_data="master_movimenti")],
            [InlineKeyboardButton("✅ Conferma Pagamenti", callback_data="master_conferma")],
            [InlineKeyboardButton("👥 Lista Utenti", callback_data="master_utenti")],
            [InlineKeyboardButton("💵 Imposta Costo", callback_data="master_costo")],
        ])
    else:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("📊 Balance Table", callback_data="master_saldi")],
            [InlineKeyboardButton("👤 User Movements", callback_data="master_movimenti")],
            [InlineKeyboardButton("✅ Confirm Payments", callback_data="master_conferma")],
            [InlineKeyboardButton("👥 User List", callback_data="master_utenti")],
            [InlineKeyboardButton("💵 Set Cost", callback_data="master_costo")],
        ])


def get_language_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🇮🇹 Italiano", callback_data="lang_it"),
            InlineKeyboardButton("🇬🇧 English", callback_data="lang_en")
        ]
    ])
