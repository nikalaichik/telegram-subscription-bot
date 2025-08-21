import logging
from datetime import datetime
from aiogram import Router, html
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from app.validators import DataValidator
import config
from app.database import Database

admin_router = Router()
#db = Database()


@admin_router.message(Command("stats"))
async def admin_stats(message: Message, db: Database) -> None:
    """Статистика для администраторов"""
    # Проверяем, является ли пользователь администратором
    if message.from_user.id not in config.ADMIN_IDS:
        await message.answer("❌ У вас нет прав для выполнения этой команды.")
        return

    try:
        stats = await db.get_stats()

        # Дополнительная статистика
        async with db.get_connection() as conn:
            # Пользователи по месяцам
            cursor = await conn.execute("""
                SELECT strftime('%Y-%m', sub_start) as month, COUNT(*) as count
                FROM users
                WHERE sub_start >= datetime('now', '-12 months')
                GROUP BY month
                ORDER BY month DESC
                LIMIT 6
            """)
            monthly_stats = await cursor.fetchall()

            # Доход за текущий месяц (примерно)
            cursor = await conn.execute("""
                SELECT COUNT(*) * 30 as estimated_revenue
                FROM users
                WHERE strftime('%Y-%m', sub_start) = strftime('%Y-%m', 'now')
            """)
            monthly_revenue = (await cursor.fetchone())[0]

        stats_text = f"""
📊 <b>Статистика бота</b>

👥 Пользователи:
• Всего: {stats['total_users']}
• Активных: {stats['active_users']}
• Неактивных: {stats['inactive_users']}

💰 Доход (приблизительно):
• За текущий месяц: ~{monthly_revenue} BYN

📈 Новые пользователи по месяцам:
"""

        for month_data in monthly_stats:
            month, count = month_data
            stats_text += f"• {month}: {count} чел.\n"

        await message.answer(stats_text)

    except Exception as e:
        logging.error(f"Ошибка при получении статистики: {e}")
        await message.answer("❌ Ошибка при получении статистики.")


@admin_router.message(Command("user"))
async def admin_user_info(message: Message, db: Database) -> None:
    """Информация о пользователе"""
    if message.from_user.id not in config.ADMIN_IDS:
        return

        # Извлекаем ID из команды /user 123456789
    args = message.text.split()
    if len(args) != 2:
        await message.answer("❌ Использование: /user <user_id>")
        return

    user_id = DataValidator.validate_user_id(args[1])
    # Проверяем результат валидации
    if user_id is None:
        await message.answer("❌ Некорректный ID пользователя. Пожалуйста, введите только цифры.")
        return
    try:
        user_data = await db.get_user(user_id)

        if not user_data:
            await message.answer("❌ Пользователь не найден.")
            return

        sub_end = datetime.fromisoformat(user_data['sub_end'])
        days_left = (sub_end - datetime.now()).days
        status = "✅ Активна" if days_left > 0 else "❌ Истекла"

        user_info = f"""
👤 <b>Информация о пользователе</b>

🆔 ID: {user_data['user_id']}
📝 Имя: {html.bold(user_data.get('full_name', 'Неизвестно'))}
🏷 Username: @{user_data.get('username', 'не указан')}

📅 Подписка:
• Статус: {status}
• Начало: {datetime.fromisoformat(user_data['sub_start']).strftime('%d.%m.%Y %H:%M')}
• Окончание: {sub_end.strftime('%d.%m.%Y %H:%M')}
• Дней осталось: {max(0, days_left)}
• Количество оплат: {user_data.get('payment_count', 1)}
"""

        await message.answer(user_info)

    except ValueError:
        await message.answer("❌ Некорректный ID пользователя.")
    except Exception as e:
        logging.error(f"Ошибка при получении информации о пользователе: {e}")
        await message.answer("❌ Ошибка при получении информации.")


@admin_router.message(Command("broadcast"))
async def admin_broadcast(message: Message, db: Database) -> None:
    """Рассылка сообщений всем пользователям"""
    if message.from_user.id not in config.ADMIN_IDS:
        return

    # Получаем текст сообщения после команды
    text_parts = message.text.split(maxsplit=1)
    if len(text_parts) < 2:
        await message.answer("❌ Использование: /broadcast <текст сообщения>")
        return

    broadcast_text = text_parts[1]

    try:
        # Получаем всех активных пользователей
        user_ids = await db.get_active_user_ids()

        if not user_ids:
            await message.answer("Активных пользователей для рассылки не найдено.")
            return

        sent_count = 0
        failed_count = 0

        # Отправляем сообщение каждому пользователю
        for user_id in user_ids:
            try:
                await message.bot.send_message(user_id, broadcast_text)
                sent_count += 1
            except (TelegramBadRequest, TelegramForbiddenError):
                failed_count += 1
                continue

        result_text = f"""
✅ <b>Рассылка завершена</b>

📤 Отправлено: {sent_count}
❌ Не доставлено: {failed_count}
👥 Всего получателей: {len(user_ids)}
"""

        await message.answer(result_text)

    except Exception as e:
        logging.error(f"Ошибка при рассылке: {e}")
        await message.answer("❌ Ошибка при выполнении рассылки.")