# -*- coding: utf-8 -*-

import sqlite3
from config import DB_PATH
from logger_setup import logger


def get_connection():
    """Создает новое подключение к базе данных"""
    return sqlite3.connect(DB_PATH, timeout=10, check_same_thread=False)


def init_db():
    """Создает таблицы, если они еще не существуют"""
    try:
        with get_connection() as conn:
            cursor = conn.cursor()

            # Таблица подписок
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS subscriptions (
                    user_id INTEGER PRIMARY KEY,
                    subscription INTEGER DEFAULT 0
                )
            """)

            # Таблица платежей
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS payments (
                    user_id INTEGER,
                    payment_id TEXT PRIMARY KEY,
                    status TEXT,
                    amount REAL,
                    email TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    notified INTEGER DEFAULT 0
                )
            """)

            # Индекс для ускорения выборок по user_id
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_payments_user
                ON payments (user_id)
            """)

            conn.commit()
    except Exception as e:
        logger.error(f"Ошибка при инициализации базы данных: {e}")
