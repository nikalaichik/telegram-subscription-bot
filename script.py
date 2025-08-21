import time
import logging
from datetime import datetime
from math import ceil
from aiogram import Bot, html
import config
from app.database import Database
from app.keyboards import subscription_plans

#db = Database()


async def check_subscriptions(bot: Bot, db: Database) -> None:
    """Ежедневная проверка подписок"""
    try:
        expired_users, remind_users = await db.check_expiring_subscriptions()
        admins = await bot.get_chat_administrators(chat_id=config.CHANNEL_ID)

        # Обработка истекших подписок
        for user in expired_users:
            try:
                # Удаляем из канала
                await bot.ban_chat_member(
                    config.CHANNEL_ID,
                    user['user_id'],
                    until_date=int(ceil(time.time())) + 60  # Бан на 1 минуту
                )

                # Сразу разбаниваем (просто удаляем)
                await bot.unban_chat_member(config.CHANNEL_ID, user['user_id'])

                # Уведомляем пользователя
                await bot.send_message(
                    user['user_id'],
                    f"⏰ Срок вашей подписки истек.\n"
                    f"Доступ к каналу приостановлен.\n\n"
                    f"💡 Продлите подписку, чтобы снова получить доступ:",
                    reply_markup=subscription_plans()
                )

                # Уведомляем администраторов
                await notify_admins_about_removal(bot, user, admins)

            except Exception as e:
                logging.error(f"Ошибка при удалении пользователя {user['user_id']}: {e}")

        # Напоминания
        for user in remind_users:
            try:
                sub_end = datetime.fromisoformat(user['sub_end'])
                days_left = (sub_end - datetime.now()).days

                if days_left in config.REMINDER_DAYS:  # Напоминаем за 3 и 1 день
                    day_word = "день" if days_left == 1 else "дня"
                    await bot.send_message(
                        user['user_id'],
                        f"⚠️ Ваша подписка заканчивается через {days_left} {day_word}!\n\n"
                        f"📅 Дата окончания: {sub_end.strftime('%d.%m.%Y')}\n\n"
                        f"💡 Продлите подписку заранее, чтобы не потерять доступ:",
                        reply_markup=subscription_plans()
                    )
            except Exception as e:
                logging.error(f"Ошибка при отправке напоминания пользователю {user['user_id']}: {e}")

        logging.info(f"Проверка завершена: удалено {len(expired_users)}, напоминаний {len(remind_users)}")

    except Exception as e:
        logging.error(f"Ошибка при проверке подписок: {e}")


async def notify_admins_about_removal(bot: Bot, user: dict, admins) -> None:
    """Уведомление администраторов об удалении пользователя"""
    message_text = (
        f"🚫 Пользователь удален из канала\n\n"
        f"👤 Имя: {html.bold(user.get('full_name', 'Неизвестно'))}\n"
        f"🆔 Username: @{user.get('username', 'не указан')}\n"
        f"🔢 ID: {user['user_id']}\n"
        f"📅 Подписка истекла"
    )

    for admin in admins:
        if not admin.user.is_bot:
            try:
                await bot.send_message(admin.user.id, message_text)
            except Exception as e:
                logging.warning(f"Не удалось отправить уведомление админу {admin.user.id}")