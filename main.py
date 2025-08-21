import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNetworkError, TelegramServerError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import config
from app.database import Database
from router import router
from script import check_subscriptions
from app.middleware import ErrorHandlingMiddleware, RateLimitMiddleware
from app.admin import admin_router

# Инициализация
#db = Database()
#dp = Dispatcher()
#dp.include_router(router)


async def on_startup(bot: Bot, **data) -> None:
    """Действия при запуске бота"""
    try:
        logging.info("🚀 Запуск бота...")

        # Инициализируем базу данных
        #await db.init_db()
        # ✅ ПОЛУЧАЕМ db ИЗ ПЕРЕДАННЫХ ДАННЫХ
        db = data.get('db')
        if not db:
            logging.error("❌ Экземпляр базы данных не был передан в on_startup!")
            return
        logging.info("✅ База данных инициализирована")

        # Получаем информацию о боте
        bot_info = await bot.get_me()
        logging.info(f"✅ Бот запущен: @{bot_info.username} ({bot_info.full_name})")

        # Проверяем доступ к каналу
        try:
            chat_info = await bot.get_chat(config.CHANNEL_ID)
            logging.info(f"✅ Подключен к каналу: {chat_info.title}")
        except Exception as e:
            logging.error(f"❌ Ошибка доступа к каналу {config.CHANNEL_ID}: {e}")

        # Получаем статистику
        stats = await db.get_stats()
        logging.info(f"📊 Статистика: {stats['active_users']} активных из {stats['total_users']} всего")

    except Exception as e:
        logging.error(f"❌ Ошибка при запуске: {e}")
        raise


async def on_shutdown(bot: Bot) -> None:
    """Действия при остановке бота"""
    logging.info("🛑 Остановка бота...")

    try:
        # Здесь можно добавить очистку ресурсов
        await bot.session.close()
        logging.info("✅ Ресурсы освобождены")
    except Exception as e:
        logging.error(f"❌ Ошибка при остановке: {e}")


def setup_logging() -> None:
    """Настройка системы логирования"""
    # Создаем форматтер
    formatter = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Настраиваем логирование в файл
    file_handler = logging.FileHandler(config.LOG_FILE, encoding='utf-8')
    file_handler.setFormatter(formatter)
    file_handler.setLevel(config.LOG_LEVEL)

    # Настраиваем логирование в консоль
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(config.LOG_LEVEL)

    # Настраиваем основной логгер
    logging.basicConfig(
        level=config.LOG_LEVEL,
        handlers=[file_handler, console_handler]
    )

    # Отключаем излишне подробное логирование библиотек
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)
    logging.getLogger('apscheduler').setLevel(logging.WARNING)


def setup_scheduler(bot: Bot, db: Database) -> AsyncIOScheduler:
    """Настройка планировщика задач"""
    scheduler = AsyncIOScheduler(timezone=config.TIMEZONE)

    job_kwargs = {'bot': bot, 'db': db}

    # Проверка подписок каждый день в 9:00
    scheduler.add_job(
        check_subscriptions,
        CronTrigger(hour=9, minute=0),
        kwargs=job_kwargs,
        id="check_subscriptions",
        name="Проверка подписок",
        misfire_grace_time=3600  # Разрешаем запуск с опозданием до 1 часа
    )

    # Дополнительная проверка в 21:00 для напоминаний
    scheduler.add_job(
        check_subscriptions,
        CronTrigger(hour=21, minute=0),
        kwargs=job_kwargs,
        id="evening_check",
        name="Вечерняя проверка подписок"
    )

    logging.info("✅ Планировщик настроен")
    return scheduler


async def main() -> None:
    """Основная функция"""
    # Настройка логирования
    setup_logging()
    logging.info("=" * 50)
    logging.info("🤖 TELEGRAM BOT SUBSCRIPTION MANAGER")
    logging.info("=" * 50)

    # Проверка конфигурации
    if not config.BOT_TOKEN:
        logging.error("❌ BOT_TOKEN не установлен!")
        return

    if not config.PAYMENTS_TOKEN:
        logging.error("❌ PAYMENTS_TOKEN не установлен!")
        return

    if not config.CHANNEL_ID:
        logging.error("❌ CHANNEL_ID не установлен!")
        return

    dp = Dispatcher() # <--- Создаем диспетчер здесь
    dp.include_router(router)
    dp.include_router(admin_router)

    db = Database()
    await db.init_db()# Инициализируем базу данных при старте
    dp.update.middleware(ErrorHandlingMiddleware())
    # RateLimitMiddleware применяем к сообщениям, чтобы защитить от спама командами
    # Используем значение из нашего конфиг-файла!
    dp.message.middleware(RateLimitMiddleware(rate_limit=config.RATE_LIMIT_TIME))
    # Инициализация бота
    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    # Настройка планировщика
    scheduler = setup_scheduler(bot, db)

    dp['db'] = db
    dp['scheduler'] = scheduler

    # Регистрация обработчиков событий
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    try:
        # Запуск планировщика
        scheduler.start()
        logging.info("✅ Планировщик запущен")

        # Запуск бота
        logging.info("🚀 Запуск polling...")
        await dp.start_polling(
            bot,
            skip_updates=True,  # Пропускаем накопившиеся обновления
            allowed_updates=dp.resolve_used_update_types(),
        )
    except (TelegramNetworkError, TelegramServerError) as e:
        logging.error(f"❌ Сетевая ошибка Telegram: {e}")
        logging.info("🔄 Попробуйте перезапустить бота через несколько минут")

    except KeyboardInterrupt:
        logging.info("⏹️ Получен сигнал остановки")

    except Exception as e:
        logging.error(f"❌ Критическая ошибка: {e}")
        logging.exception("Детали ошибки:")

    finally:
        # Остановка планировщика
        if scheduler.running:
            scheduler.shutdown(wait=False)
            logging.info("✅ Планировщик остановлен")

        # Закрытие сессии бота
        await bot.session.close()
        logging.info("✅ Сессия бота закрыта")


if __name__ == "__main__":
    try:
        # Проверка версии Python
        if sys.version_info < (3, 8):
            print("❌ Требуется Python 3.8 или выше!")
            sys.exit(1)

        # Запуск бота
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\n👋 До свидания!")
    except Exception as e:
        print(f"💥 Критическая ошибка при запуске: {e}")
        sys.exit(1)
