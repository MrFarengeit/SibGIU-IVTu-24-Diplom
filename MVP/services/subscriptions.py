# -*- coding: utf-8 -*-

from database.db_queries import is_subscription_active
from config import CHANNEL_PLAT  # пример канала для ссылки
from logger_setup import logger

def get_subscription_status(user_id: int) -> str:
    """
    Возвращает статус подписки пользователя и ссылку на канал.
    """
    try:
        sub_type = is_subscription_active(user_id)
        if sub_type > 0:
            return f"Ваша подписка активна\n\nВаша ссылка: {CHANNEL_PLAT}"
        return "У вас нет активной подписки"
    except Exception as e:
        logger.error(f"Ошибка в функции get_subscription_status: {e}")
        return "Не удалось получить статус подписки"
