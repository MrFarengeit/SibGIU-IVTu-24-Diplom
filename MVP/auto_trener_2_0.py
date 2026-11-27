# -*- coding: utf-8 -*-

import time
from bot_instance import bot
from database.db_init import init_db
from handlers import callbacks, join_requests, admin_panel
from logger_setup import logger
from config import ADMINS

if __name__ == "__main__":
    try:
        init_db()
        logger.info("База данных инициализирована")
    except Exception as e:
        logger.error(f"Ошибка инициализации базы в db_init: {e}")

    logger.info("Бот запущен и готов к работе...")

    # Отправка сообщения владельцу (первому админу)
    try:
        if ADMINS:
            bot.send_message(ADMINS[0], "Бот запущен и готов к работе...")
            logger.info(f"Сообщение о запуске отправлено администратору {ADMINS[0]}")

    except Exception as e:
        logger.error(f"Не удалось отправить сообщение о запуске администратору: {e}")

    bot.infinity_polling(timeout=60)
