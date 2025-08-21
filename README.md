# 🤖 Telegram Subscription Bot

Бот для управления платными подписками на закрытые Telegram каналы с автоматической проверкой истечения подписок и напоминаниями.

## 🚀 Возможности

- ✅ Прием платежей через Telegram Payments
- 📅 Автоматическая проверка истечения подписок
- 🔔 Напоминания за 3 и 1 день до окончания
- 📊 Статистика и аналитика для администраторов
- 🎯 Гибкая система тарифов (1, 3, 6 месяцев)
- 🔐 Автоматическое создание пригласительных ссылок
- 📨 Рассылки для пользователей
- 💾 Резервное копирование данных

## 📋 Требования

- Python 3.8+
- SQLite
- Telegram Bot Token
- Payment Provider Token

## 🛠 Установка

1. **Клонирование репозитория:**
```bash
git clone <repository-url>
cd telegram-subscription-bot
```

2. **Установка зависимостей:**
```bash
pip install -r requirements.txt
```

3. **Настройка переменных окружения:**
```bash
cp .env.example .env
# Отредактируйте .env файл со своими данными
```

4. **Инициализация базы данных:**
```bash
python scripts/migrate_db.py
```

5. **Запуск бота:**
```bash
python main.py
```

## 🐳 Docker

Для запуска через Docker:

```bash
docker-compose up -d
```

## ⚙️ Конфигурация

Основные параметры в `.env`:

```env
BOT_TOKEN=your_bot_token_here
PAYMENTS_TOKEN=your_payment_token_here
CHANNEL_ID=-1001234567890
ADMIN_IDS=123456789,987654321
TIMEZONE=Europe/Minsk
```

## 📊 Администрирование

Команды для администраторов:

- `/stats` - получить статистику бота
- `/user <user_id>` - информация о пользователе
- `/broadcast <message>` - рассылка сообщения

## 🔄 Резервное копирование

Автоматическое создание бэкапов:

```bash
python scripts/backup.py --source app/bot.db --backup-dir backups
```

## 🧪 Тестирование

Запуск тестов:

```bash
pytest tests/
```

## 📝 Структура проекта

```
telegram-subscription-bot/
├── app/
│   ├── database.py      # Работа с БД
│   ├── keyboards.py     # Клавиатуры
│   ├── middleware.py    # Middleware
│   ├── admin.py         # Админ функции
│   ├── utils.py         # Утилиты
│   └── validators.py    # Валидация
├── scripts/
│   ├── backup.py        # Резервное копирование
│   └── migrate_db.py    # Миграции БД
├── tests/               # Тесты
├── main.py             # Точка входа
├── router.py           # Основные роуты
├── script.py           # Фоновые задачи
├── config.py           # Конфигурация
└── requirements.txt    # Зависимости
```

## 🔐 Безопасность

- Параметризованные SQL запросы
- Rate limiting для API
- Валидация всех входных данных
- Логирование действий
- Обработка ошибок

## 🤝 Поддержка

При возникновении проблем:

1. Проверьте логи в файле `bot.log`
2. Убедитесь в корректности токенов
3. Проверьте права бота в канале

## 📄 Лицензия

MIT License - см. LICENSE файл.