# -*- coding: utf-8 -*-

from bot_instance import bot
from database.db_queries import is_subscription_active
from logger_setup import logger


def handle_join(user_id: int, chat_id: int, has_access: bool):
    """Одобряет или отклоняет запрос на вступление."""
    try:
        if has_access:
            bot.approve_chat_join_request(chat_id, user_id)
            logger.info(f"Пользователь {user_id} одобрен в {chat_id}")
        else:
            bot.decline_chat_join_request(chat_id, user_id)
            logger.warning(f"Пользователь {user_id} отклонён в {chat_id}")
    except Exception as e:
        logger.error(f"Ошибка в функции handle_join_request: {e}")


@bot.chat_join_request_handler()
def handle_join_request(join_request):
    """
    Обрабатывает запросы на вступление в канал.
    Разрешает доступ только при наличии активной подписки.
    """
    try:
        user_id = join_request.from_user.id
        chat_id = join_request.chat.id

        logger.info(f"Запрос на вступление от {user_id} в канал {chat_id}")

        sub_type = is_subscription_active(user_id)
        logger.info(f"Тип подписки у пользователя {user_id}: {sub_type}")

        handle_join(user_id, chat_id, sub_type > 0)

    except Exception as e:
        print(f"Ошибка в функции handle_join_request: {e}")
