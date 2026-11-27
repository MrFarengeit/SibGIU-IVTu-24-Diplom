# -*- coding: utf-8 -*-
import telebot
from yookassa import Configuration
from config import BOT_TOKEN, YOOKASSA_SHOP_ID, YOOKASSA_SECRET_KEY
from logger_setup import logger


# --- Проверка обязательных параметров ---
if not BOT_TOKEN:
    raise ValueError("Не указан токен бота (BOT_TOKEN) в config.py или .env")

# --- Создание экземпляра бота ---
# parse_mode='HTML' позволяет форматировать сообщения в Telegram
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
logger.info(f"Модуль Telebot создан")


# --- Настройка YooKassa ---
if not YOOKASSA_SHOP_ID or not YOOKASSA_SECRET_KEY:
    print("Внимание: YooKassa не настроена. Платежи могут не работать.")
else:
    Configuration.account_id = YOOKASSA_SHOP_ID
    Configuration.secret_key = YOOKASSA_SECRET_KEY
