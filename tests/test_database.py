import pytest
import asyncio
import tempfile
import os
from datetime import datetime, timedelta
from aiogram.types import User as TgUser
import aiosqlite
from app.database import Database


@pytest.fixture
def temp_db():
    # Создаем временную БД для тестов
    with tempfile.NamedTemporaryFile(delete=False) as f:
        db_path = f.name

    db = Database(db_path)
    yield db

    # Очищаем после тестов
    try:
        os.unlink(db_path)
    except FileNotFoundError:
        pass


@pytest.mark.asyncio
async def test_database_init(temp_db):
    """Тест инициализации базы данных"""
    await temp_db.init_db()
    # Проверяем, что таблицы созданы
    async with aiosqlite.connect(temp_db.db_path) as conn:
        cursor = await conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = await cursor.fetchall()
        assert len(tables) > 0


@pytest.mark.asyncio
async def test_add_user(temp_db):
    """Тест добавления нового пользователя"""
    await temp_db.init_db()

    # Создаем mock пользователя
    user = TgUser(id=123456, is_bot=False, first_name="Test", username="testuser")

    # Добавляем пользователя
    result = await temp_db.add_or_extend_subscription(user, 1)
    assert result is True

    # Проверяем, что пользователь добавлен
    user_data = await temp_db.get_user(123456)
    assert user_data is not None
    assert user_data['user_id'] == 123456
    assert user_data['username'] == "testuser"
    assert user_data['full_name'] == "Test"
    assert user_data['payment_count'] == 1

    # Проверяем даты
    sub_start = datetime.fromisoformat(user_data['sub_start'])
    sub_end = datetime.fromisoformat(user_data['sub_end'])
    assert sub_end > sub_start

@pytest.mark.asyncio
async def test_extend_subscription_active(temp_db):
    """Тест продления активной подписки"""
    await temp_db.init_db()

    user = TgUser(id=123456, is_bot=False, first_name="Test", username="testuser")

    # Добавляем пользователя с подпиской на 1 месяц
    await temp_db.add_or_extend_subscription(user, 1)

    # Получаем данные пользователя
    user_data = await temp_db.get_user(123456)
    first_sub_end = datetime.fromisoformat(user_data['sub_end'])

    # Продлеваем подписку на еще 1 месяц
    await temp_db.add_or_extend_subscription(user, 1)

    # Проверяем, что подписка продлена
    user_data = await temp_db.get_user(123456)
    new_sub_end = datetime.fromisoformat(user_data['sub_end'])

    # Новая дата окончания должна быть примерно на месяц позже
    assert new_sub_end > first_sub_end
    # Проверяем, что разница примерно 30 дней
    diff = new_sub_end - first_sub_end
    assert 28 <= diff.days <= 32  # Учитываем возможные погрешности

    # Счетчик платежей должен увеличиться
    assert user_data['payment_count'] == 2

@pytest.mark.asyncio
async def test_extend_expired_subscription(temp_db):
    """Тест продления истекшей подписки"""
    await temp_db.init_db()

    user = TgUser(id=123456, is_bot=False, first_name="Test")

    # Добавляем пользователя
    await temp_db.add_or_extend_subscription(user, 1)

    # Искусственно устанавливаем истекшую подписку
    past_date = datetime.now() - timedelta(days=5)
    async with aiosqlite.connect(temp_db.db_path) as conn:
        await conn.execute(
            "UPDATE users SET sub_end = ? WHERE user_id = ?",
            (past_date, 123456)
        )
        await conn.commit()

    # Продлеваем истекшую подписку
    await temp_db.add_or_extend_subscription(user, 1)

    # Проверяем, что подписка продлена от текущего момента
    user_data = await temp_db.get_user(123456)
    new_sub_end = datetime.fromisoformat(user_data['sub_end'])
    now = datetime.now()

    # Подписка должна заканчиваться примерно через месяц от сегодня
    diff = new_sub_end - now
    assert 28 <= diff.days <= 32

@pytest.mark.asyncio
async def test_check_expiring_subscriptions(temp_db):
    """Тест проверки истекающих подписок"""
    await temp_db.init_db()

    # Создаем пользователей с разными статусами подписки
    user1 = TgUser(id=111, is_bot=False, first_name="Expired")
    user2 = TgUser(id=222, is_bot=False, first_name="Expires in 2 days")
    user3 = TgUser(id=333, is_bot=False, first_name="Active")

    # Добавляем пользователей
    await temp_db.add_or_extend_subscription(user1, 1)
    await temp_db.add_or_extend_subscription(user2, 1)
    await temp_db.add_or_extend_subscription(user3, 1)

    # Устанавливаем разные даты окончания подписки
    now = datetime.now()
    async with aiosqlite.connect(temp_db.db_path) as conn:
        # Истекшая подписка
        await conn.execute(
            "UPDATE users SET sub_end = ? WHERE user_id = ?",
            (now - timedelta(days=1), 111)
        )
        # Истекает через 2 дня
        await conn.execute(
            "UPDATE users SET sub_end = ? WHERE user_id = ?",
            (now + timedelta(days=2), 222)
        )
        # Активная подписка (истекает через месяц)
        await conn.execute(
            "UPDATE users SET sub_end = ? WHERE user_id = ?",
            (now + timedelta(days=30), 333)
        )
        await conn.commit()

    # Проверяем истекающие подписки
    expired, to_remind = await temp_db.check_expiring_subscriptions()

    # Должен быть один истекший пользователь
    assert len(expired) == 1
    assert expired[0]['user_id'] == 111

    # Должен быть один пользователь для напоминания
    assert len(to_remind) == 1
    assert to_remind[0]['user_id'] == 222

    # Проверяем, что истекший пользователь удален из БД
    deleted_user = await temp_db.get_user(111)
    assert deleted_user is None

    # Остальные пользователи должны остаться
    user2_data = await temp_db.get_user(222)
    user3_data = await temp_db.get_user(333)
    assert user2_data is not None
    assert user3_data is not None

@pytest.mark.asyncio
async def test_get_stats(temp_db):
    """Тест получения статистики"""
    await temp_db.init_db()

    # Изначально статистика должна быть пустой
    stats = await temp_db.get_stats()
    assert stats['total_users'] == 0
    assert stats['active_users'] == 0
    assert stats['inactive_users'] == 0

    # Добавляем пользователей
    user1 = TgUser(id=111, is_bot=False, first_name="Active")
    user2 = TgUser(id=222, is_bot=False, first_name="Inactive")

    await temp_db.add_or_extend_subscription(user1, 1)  # Активный
    await temp_db.add_or_extend_subscription(user2, 1)  # Будет неактивным

    # Делаем одного пользователя неактивным
    past_date = datetime.now() - timedelta(days=1)
    async with aiosqlite.connect(temp_db.db_path) as conn:
        await conn.execute(
            "UPDATE users SET sub_end = ? WHERE user_id = ?",
            (past_date, 222)
        )
        await conn.commit()

    # Проверяем статистику
    stats = await temp_db.get_stats()
    assert stats['total_users'] == 2
    assert stats['active_users'] == 1
    assert stats['inactive_users'] == 1

@pytest.mark.asyncio
async def test_get_user_not_found(temp_db):
    """Тест получения несуществующего пользователя"""
    await temp_db.init_db()

    # Пытаемся получить несуществующего пользователя
    user_data = await temp_db.get_user(999999)
    assert user_data is None

@pytest.mark.asyncio
async def test_subscription_multiple_months(temp_db):
    """Тест подписки на несколько месяцев"""
    await temp_db.init_db()

    user = TgUser(id=123456, is_bot=False, first_name="Test")

    # Добавляем подписку на 3 месяца
    await temp_db.add_or_extend_subscription(user, 3)

    # Проверяем, что подписка корректно рассчитана
    user_data = await temp_db.get_user(123456)
    sub_start = datetime.fromisoformat(user_data['sub_start'])
    sub_end = datetime.fromisoformat(user_data['sub_end'])

    # Разница должна быть примерно 90 дней (3 месяца * 30 дней)
    diff = sub_end - sub_start
    assert 85 <= diff.days <= 95  # Учитываем погрешности

if __name__ == "__main__":
    pytest.main([__file__])