# -*- coding: utf-8 -*-

import time
from yookassa import Payment
from bot_instance import bot
from telebot import types
from config import ADMINS, CHANNEL_PLAT, CHANNEL_CITY, CHANNEL_FULL
from services.utils import can_send_message, read_text_from_file
from database.db_queries import is_subscription_active
from database.db_init import get_connection
from logger_setup import logger
from services.reminders import cancel_reminder


def create_payment(user_id: int, price: float, sub_num: int, sub_name: str):
    """Создаёт платёж в YooKassa для одноразовой подписки."""
    try:
        payment = Payment.create({
            "amount": {"value": f"{price:.2f}", "currency": "RUB"},
            "confirmation": {
                "type": "redirect",
                "return_url": f"https://t.me/{bot.get_me().username}"
            },
            "capture": True,
            "description": f"Покупка курса '{sub_name}' (User ID: {user_id})",
            "payment_method_types": ["bank_card", "sberbank", "yoo_money", "sbp"],
            "receipt": {
                "customer": {"email": "kmv4uto@yandex.ru"},
                "items": [{
                    "description": f"Курс '{sub_name}'",
                    "quantity": "1",
                    "amount": {"value": f"{price:.2f}", "currency": "RUB"},
                    "vat_code": "1",
                    "payment_mode": "full_prepayment",
                    "payment_subject": "service"
                }]
            }
        })
        return payment
    except Exception as e:
        logger.error(f"Ошибка при создании платежа: {e}")
        return None


def send_subscription_message(user_id: int, sub_type: int):
    """Отправка пользователю сообщения с кнопкой на канал."""
    try:
        if not can_send_message(bot, user_id):
            return

        markup = types.InlineKeyboardMarkup()
        links = {
            1: ("Площадка (4 урока)", CHANNEL_PLAT),
            2: ("Город (11 уроков)", CHANNEL_CITY),
            3: ("Площадка + Город (15 уроков)", CHANNEL_FULL)
        }
        if sub_type in links:
            title, url = links[sub_type]
            markup.add(types.InlineKeyboardButton(title, url=url))

        text = read_text_from_file("texts/succesful_payment.txt") or "Оплата прошла успешно!"
        bot.send_message(user_id, text, reply_markup=markup)
    except Exception as e:
        logger.warning(f"Не удалось отправить сообщение пользователю {user_id}: {e}")


def check_payment_status(payment_id: str, user_id: int, sub_num: int, sub_name: str):
    """Проверяет статус платежа и активирует подписку."""
    for _ in range(12):
        try:
            payment = Payment.find_one(payment_id)
            if not payment:
                time.sleep(10)
                continue

            if payment.status == "succeeded":
                cancel_reminder(user_id)

            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT status, notified FROM payments WHERE payment_id=?",
                    (payment_id,)
                )
                row = cursor.fetchone()

                if payment.status == "succeeded" and (not row or row[1] == 0):
                    cursor.execute("""
                        INSERT INTO payments (payment_id, user_id, status, notified)
                        VALUES (?, ?, ?, 1)
                        ON CONFLICT(payment_id) DO UPDATE SET
                            user_id = excluded.user_id,
                            status = excluded.status,
                            notified = 1
                    """, (payment_id, user_id, 'succeeded'))

                    logger.info(f"Активируем подписку: user={user_id}, sub_num={repr(sub_num)} ({type(sub_num)})")

                    cursor.execute("""
                        INSERT INTO subscriptions (user_id, subscription)
                        VALUES (?, ?)
                        ON CONFLICT(user_id) DO UPDATE SET
                            subscription = excluded.subscription
                    """, (user_id, sub_num))
                    logger.info(f"Подписка оформлена: user={user_id}, sub_num={repr(sub_num)} ({type(sub_num)})")
                    conn.commit()

                    # Отправка сообщения пользователю
                    sub_type = is_subscription_active(user_id)
                    send_subscription_message(user_id, sub_type)
                    logger.info(f"Платеж {payment.id} пользователя {user_id} успешно завершён, подписка {sub_name} активирована")

                    # Уведомление админов
                    for admin in ADMINS[:2] + ADMINS[3:]:
                        try:
                            bot.send_message(admin, f"Пользователь {user_id} купил курс '{sub_name}'")
                        except Exception as e:
                            logger.warning(f"Не удалось отправить сообщение админу {admin}: {e}")
                    return

            time.sleep(60)

        except Exception as e:
            logger.error(f"Ошибка проверки платежа: {e}")
            time.sleep(10)
