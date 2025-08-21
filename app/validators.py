import re
from typing import Optional, Union
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation


class DataValidator:
    """Класс для валидации данных"""

    @staticmethod
    def validate_user_id(user_id: Union[str, int]) -> Optional[int]:
        """Валидация ID пользователя"""
        try:
            uid = int(user_id)
            # Telegram user IDs are positive integers
            if uid > 0 and uid < 10**12:  # Разумный верхний лимит
                return uid
        except (ValueError, TypeError):
            pass
        return None

    @staticmethod
    def validate_subscription_months(months: Union[str, int]) -> Optional[int]:
        """Валидация количества месяцев подписки"""
        try:
            m = int(months)
            if 1 <= m <= 12:  # От 1 до 12 месяцев
                return m
        except (ValueError, TypeError):
            pass
        return None

    @staticmethod
    def validate_telegram_username(username: str) -> bool:
        """Валидация Telegram username"""
        if not username or not isinstance(username, str):
            return False

        # Убираем @ если есть
        clean_username = username.lstrip('@')

        # Telegram username правила:
        # - От 5 до 32 символов
        # - Начинается с буквы
        # - Содержит только буквы, цифры и подчеркивания
        # - Не заканчивается на _
        pattern = r'^[a-zA-Z][a-zA-Z0-9_]{4,31}$'

        if not re.match(pattern, clean_username):
            return False