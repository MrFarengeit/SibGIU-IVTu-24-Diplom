# -*- coding: utf-8 -*-
from database.db_init import get_connection
from logger_setup import logger

def is_subscription_active(user_id: int) -> int:
    """
    Проверяет, есть ли активная подписка у пользователя.
    Возвращает:
        0 - если подписки нет
        1/2/3 - в зависимости от типа подписки
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT subscription FROM subscriptions WHERE user_id = ?",
                (user_id,)
            )
            result = cursor.fetchone()
            return int(result[0]) if result else 0
    except Exception as e:
        logger.error(f"Ошибка в is_subscription_active: {e}")
        return 0
