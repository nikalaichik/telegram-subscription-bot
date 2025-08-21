import os
from dotenv import load_dotenv
from typing import List

load_dotenv()

# Основные настройки бота
BOT_TOKEN = os.getenv("BOT_TOKEN")
PAYMENTS_TOKEN = os.getenv("PAYMENTS_TOKEN")
CHANNEL_ID = int(os.getenv("CHANNEL_ID"))

# Настройки часового пояса
TIMEZONE = os.getenv("TIMEZONE", "Europe/Minsk")

# Настройки базы данных
DB_PATH = os.getenv("DB_PATH", "app/bot.db")

# Настройки подписки
#DEFAULT_SUBSCRIPTION_DAYS = int(os.getenv("DEFAULT_SUBSCRIPTION_DAYS", "30"))
REMINDER_DAYS: List[int] = [3, 1]  # За сколько дней напоминать

# Настройки логирования
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("LOG_FILE", "bot.log")

# Настройки безопасности
#MAX_PAYMENT_ATTEMPTS = int(os.getenv("MAX_PAYMENT_ATTEMPTS", "3"))
RATE_LIMIT_TIME = int(os.getenv("RATE_LIMIT_TIME", "2"))  # секунд

# ID администраторов (опционально, для дополнительных уведомлений)
ADMIN_IDS: List[int] = []
if os.getenv("ADMIN_IDS"):
    ADMIN_IDS = [int(x.strip()) for x in os.getenv("ADMIN_IDS").split(",")]

# Тестовый режим
#DEBUG_MODE = os.getenv("DEBUG_MODE", "False").lower() == "true"