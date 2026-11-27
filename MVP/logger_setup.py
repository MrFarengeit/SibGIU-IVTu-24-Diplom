# -*- coding: utf-8 -*-
import logging
from logging.handlers import RotatingFileHandler
import os

# Папка для логов
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

# Создаём логгер
logger = logging.getLogger("AutoTrenerBot")
logger.setLevel(logging.INFO)  # DEBUG для разработки, INFO для продакшн

# Проверяем, чтобы обработчики не дублировались при повторном импорте
if not logger.handlers:

    # Формат логов
    formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(name)s - %(message)s")

    # 1) Вывод в консоль
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)  # INFO и выше
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 2) Вывод в файл с ротацией
    file_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, "bot.log"),
        maxBytes=5_000_000,  # 5 МБ
        backupCount=3,        # до 3 резервных файлов
        encoding="utf-8"
    )
    file_handler.setLevel(logging.INFO)  # INFO и выше
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
