import logging
from typing import Callable, Dict, Any, Awaitable
from datetime import datetime, timedelta

from aiogram import BaseMiddleware
from aiogram.types import Update, Message
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError


class ErrorHandlingMiddleware(BaseMiddleware):
    """Middleware для обработки ошибок"""

    async def __call__(
        self,
        handler: Callable[[Update, Dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: Dict[str, Any]
    ) -> Any:
        try:
            return await handler(event, data)
        except TelegramForbiddenError:
            # Пользователь заблокировал бота
            logging.warning(f"Пользователь заблокировал бота: {event}")
        except TelegramBadRequest as e:
            # Некорректный запрос к API
            logging.error(f"Некорректный запрос к Telegram API: {e}")
        except Exception as e:
            # Все остальные ошибки
            logging.error(f"Необработанная ошибка: {e}")
            logging.exception("Детали ошибки:")


class RateLimitMiddleware(BaseMiddleware):
    """Middleware для ограничения частоты запросов"""

    def __init__(self, rate_limit: int):
        self.rate_limit = rate_limit
        self.user_requests = {}

    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any]
    ) -> Any:
        user_id = event.from_user.id
        current_time = datetime.now()

        # Проверяем последний запрос пользователя
        if user_id in self.user_requests:
            last_request = self.user_requests[user_id]
            if (current_time - last_request).seconds < self.rate_limit:
                # Слишком частые запросы
                await event.answer("⏳ Подождите немного перед следующим действием.")
                return

        # Записываем время запроса
        self.user_requests[user_id] = current_time

        # Очищаем старые записи (старше 5 минут)
        cutoff_time = current_time - timedelta(minutes=5)
        self.user_requests = {
            uid: time for uid, time in self.user_requests.items()
            if time > cutoff_time
        }

        return await handler(event, data)