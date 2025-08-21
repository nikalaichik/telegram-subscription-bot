FROM python:3.11-slim

WORKDIR /app

# Устанавливаем системные зависимости
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Копируем файлы требований и устанавливаем зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код приложения
COPY . .

# Создаем директорию для базы данных
RUN mkdir -p app

# Создаем пользователя для запуска приложения
RUN useradd --create-home --shell /bin/bash app
RUN chown -R app:app /app
USER app

# Запускаем бота
CMD ["python", "main.py"]