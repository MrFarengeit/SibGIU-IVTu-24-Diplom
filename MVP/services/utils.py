# -*- coding: utf-8 -*-

import telebot
from telebot.apihelper import ApiTelegramException
from logger_setup import logger


def read_text_from_file(file_path: str) -> str | None:
    """Чтение текста из файла с возвратом None при ошибке"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        logger.error(f"Ошибка чтения файла {file_path}: {e}")
        return None


def strikethrough(text: str) -> str:
    """Возвращает текст с зачёркиванием"""
    return ''.join(c + '\u0336' for c in text)


def can_send_message(bot: telebot.TeleBot, user_id: int) -> bool:
    """
    Проверяет возможность отправки сообщения пользователю.
    Возвращает False, если доступ запрещён.
    """
    try:
        bot.send_chat_action(user_id, "typing")
        return True
    except ApiTelegramException as e:
        if e.error_code == 403 or "Forbidden" in str(e):
            return False
        raise
