"""Gestione dei pulsanti inline per Money Baldo bot."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def get_main_menu_keyboard(lang="it"):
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

def get_language_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🇮🇹 Italiano", callback_data="lang_it"),
            InlineKeyboardButton("🇬🇧 English", callback_data="lang_en")
        ]
    ])
