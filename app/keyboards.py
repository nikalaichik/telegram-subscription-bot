from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton


def main_menu() -> ReplyKeyboardMarkup:
    """Главное меню"""
    keyboard = [
        [KeyboardButton(text="💳 Подписаться")],
        [KeyboardButton(text="📊 Моя подписка")],
        [KeyboardButton(text="❓ Помощь")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def subscription_plans() -> InlineKeyboardMarkup:
    """Тарифные планы"""
    keyboard = [
        [InlineKeyboardButton(text="1 месяц - 30 BYN", callback_data="subscribe_1")],
        [InlineKeyboardButton(text="3 месяца - 80 BYN 🔥", callback_data="subscribe_3")],
        [InlineKeyboardButton(text="6 месяцев - 150 BYN ⭐", callback_data="subscribe_6")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)