#!/usr/bin/env python3
#скрипт для резервного копирования

import sqlite3
import shutil
import os
from datetime import datetime
import argparse


def backup_database(source_path: str, backup_dir: str) -> str:
    '''Создание резервной копии базы данных'''

    # Создаем директорию для бэкапов если её нет
    os.makedirs(backup_dir, exist_ok=True)

    # Генерируем имя файла с timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"bot_backup_{timestamp}.db"
    backup_path = os.path.join(backup_dir, backup_filename)

    # Создаем backup через SQL команды для консистентности
    source_conn = sqlite3.connect(source_path)
    backup_conn = sqlite3.connect(backup_path)

    try:
        source_conn.backup(backup_conn)
        print(f"✅ Backup создан: {backup_path}")

        # Получаем статистику
        cursor = backup_conn.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        print(f"📊 Сохранено пользователей: {user_count}")

        return backup_path

    finally:
        source_conn.close()
        backup_conn.close()


def cleanup_old_backups(backup_dir: str, keep_days: int = 30):
    '''Удаление старых бэкапов'''

    if not os.path.exists(backup_dir):
        return

    cutoff_time = datetime.now().timestamp() - (keep_days * 24 * 3600)
    removed_count = 0

    for filename in os.listdir(backup_dir):
        if filename.startswith("bot_backup_") and filename.endswith(".db"):
            filepath = os.path.join(backup_dir, filename)
            if os.path.getctime(filepath) < cutoff_time:
                os.remove(filepath)
                removed_count += 1
                print(f"🗑️ Удален старый backup: {filename}")

    print(f"🧹 Удалено старых бэкапов: {removed_count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backup bot database")
    parser.add_argument("--source", default="app/bot.db", help="Source database path")
    parser.add_argument("--backup-dir", default="backups", help="Backup directory")
    parser.add_argument("--keep-days", type=int, default=30, help="Days to keep backups")

    args = parser.parse_args()

    if not os.path.exists(args.source):
        print(f"❌ Database not found: {args.source}")
        exit(1)

    # Создаем backup
    backup_path = backup_database(args.source, args.backup_dir)

    # Очищаем старые backups
    cleanup_old_backups(args.backup_dir, args.keep_days)

    print("✅ Backup процедура завершена")