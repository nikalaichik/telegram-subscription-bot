import aiosqlite
import logging
import config
from datetime import datetime, timedelta
from typing import Optional, Tuple, List
from aiogram.types import User


class Database:
    def __init__(self, db_path=config.DB_PATH):
        self.db_path = db_path

    async def init_db(self) -> None:
        """Инициализация базы данных с индексами"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS users(
                    user_id INTEGER NOT NULL PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    sub_start DATETIME NOT NULL,
                    sub_end DATETIME NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    payment_count INTEGER DEFAULT 1
                )
            """)

            # Создаем индекс для быстрого поиска по дате окончания
            await db.execute("CREATE INDEX IF NOT EXISTS idx_sub_end ON users(sub_end)")
            await db.commit()

    async def get_user(self, user_id: int) -> Optional[dict]:
        """Получить пользователя по ID"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                db.row_factory = aiosqlite.Row
                async with db.execute(
                    "SELECT * FROM users WHERE user_id = ?", (user_id,)
                ) as cursor:
                    row = await cursor.fetchone()
                    return dict(row) if row else None
        except Exception as e:
            logging.error(f"Ошибка при получении пользователя {user_id}: {e}")
            return None

    async def add_or_extend_subscription(self, user: User, months: int = 1) -> bool:
        """Добавить пользователя или продлить подписку"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                existing_user = await self.get_user(user.id)
                now = datetime.now()

                if existing_user:
                    # Продлеваем подписку
                    current_end = datetime.fromisoformat(existing_user['sub_end'])
                    # Если подписка еще активна, продлеваем от текущей даты окончания
                    if current_end > now:
                        new_end = current_end + timedelta(days=30 * months)
                    else:
                        # Если подписка истекла, продлеваем от текущего момента
                        new_end = now + timedelta(days=30 * months)

                    await db.execute("""
                        UPDATE users
                        SET sub_end = ?, username = ?, full_name = ?, payment_count = payment_count + 1
                        WHERE user_id = ?
                    """, (new_end, user.username, user.full_name, user.id))
                else:
                    # Новый пользователь
                    sub_end = now + timedelta(days=30 * months)
                    await db.execute("""
                        INSERT INTO users (user_id, username, full_name, sub_start, sub_end)
                        VALUES (?, ?, ?, ?, ?)
                    """, (user.id, user.username, user.full_name, now, sub_end))

                await db.commit()
                return True
        except Exception as e:
            logging.error(f"Ошибка при добавлении/продлении подписки для {user.id}: {e}")
            return False

    async def check_expiring_subscriptions(self) -> Tuple[List[dict], List[dict]]:
        """Проверка истекающих и истекших подписок"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                db.row_factory = aiosqlite.Row
                now = datetime.now()

                # Истекшие подписки
                async with db.execute(
                    "SELECT * FROM users WHERE sub_end <= ?", (now,)
                ) as cursor:
                    expired = [dict(row) for row in await cursor.fetchall()]

                # Удаляем истекшие
                await db.execute("DELETE FROM users WHERE sub_end <= ?", (now,))

                # Напоминания (за 3 дня и за 1 день)
                remind_date_3 = now + timedelta(days=3)
                remind_date_1 = now + timedelta(days=1)

                async with db.execute("""
                    SELECT * FROM users
                    WHERE (sub_end <= ? AND sub_end > ?)
                    OR (sub_end <= ? AND sub_end > ?)
                """, (remind_date_3, now, remind_date_1, now)) as cursor:
                    to_remind = [dict(row) for row in await cursor.fetchall()]

                await db.commit()
                return expired, to_remind
        except Exception as e:
            logging.error(f"Ошибка при проверке подписок: {e}")
            return [], []

    async def get_stats(self) -> dict:
        """Получить статистику пользователей"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                # Общее количество пользователей
                async with db.execute("SELECT COUNT(*) FROM users") as cursor:
                    total_users = (await cursor.fetchone())[0]

                # Активные подписки
                now = datetime.now()
                async with db.execute(
                    "SELECT COUNT(*) FROM users WHERE sub_end > ?", (now,)
                ) as cursor:
                    active_users = (await cursor.fetchone())[0]

                return {
                    'total_users': total_users,
                    'active_users': active_users,
                    'inactive_users': total_users - active_users
                }
        except Exception as e:
            logging.error(f"Ошибка при получении статистики: {e}")
            return {'total_users': 0, 'active_users': 0, 'inactive_users': 0}

    async def get_active_user_ids(self) -> List[int]:
        """Получить список ID всех пользователей с активной подпиской."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                now = datetime.now()
                async with db.execute(
                    "SELECT user_id FROM users WHERE sub_end > ?", (now,)
                ) as cursor:
                    # Преобразуем список кортежей [(123,), (456,)] в простой список [123, 456]
                    return [row[0] for row in await cursor.fetchall()]
        except Exception as e:
            logging.error(f"Ошибка при получении ID активных пользователей: {e}")
            return []