# -*- coding: utf-8 -*-

import threading
from telebot import types
from bot_instance import bot
from config import (
    SUBSCRIPTIONS, CHANNEL_ID, CHANNEL_PLAT, CHANNEL_CITY,
    CHANNEL_FULL, ADMINS
)
from database.db_queries import is_subscription_active
from database.db_init import get_connection
from services.utils import read_text_from_file
from services.subscriptions import get_subscription_status
from services.payments import create_payment, check_payment_status
from services.reminders import (
    SCENARIO_STARTED,
    SCENARIO_LESSON,
    SCENARIO_TARIFFS,
    schedule_reminder,
)
from logger_setup import logger


# ------------------------------
# Вспомогательные функции
# ------------------------------

def safe_edit_message(chat_id, message_id, text, markup=None):
    """Безопасное редактирование сообщений (чтобы не падал при ошибке API)"""
    try:
        bot.edit_message_text(
            text, chat_id, message_id, reply_markup=markup, parse_mode="HTML"
        )
    except Exception:
        try:
            # если сообщение нельзя отредактировать — просто отправим новое
            bot.delete_message(chat_id, message_id)
            bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения: {e}")


def back_button():
    """Создает универсальную кнопку 'Назад'"""
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))
    return markup


# ------------------------------
# Обработчики
# ------------------------------

@bot.message_handler(commands=['start'])
def start(message=None, user_id=None):
    """Стартовое меню"""
    try:
        text = read_text_from_file("texts/textStart.txt") or "Добро пожаловать!"
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("О проекте", callback_data="about"),
            types.InlineKeyboardButton("Уроки", callback_data="lesson")
        )
        markup.add(types.InlineKeyboardButton("Купить курс", callback_data="sub"))

        uid = user_id or (message.from_user.id if message else None)
        if uid in ADMINS:
            markup.add(types.InlineKeyboardButton("Админ-панель", callback_data="admin_panel"))

        chat_id = message.chat.id if message else uid
        photo_path = "texts/welcome.jpg"

        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO subscriptions (user_id, subscription) 
                VALUES (?, 0) 
                ON CONFLICT (user_id) DO NOTHING;
            """, (uid,))
            conn.commit()

        if message and getattr(message, "text", None) and message.text.startswith("/start"):
            schedule_reminder(uid, SCENARIO_STARTED)

        with open(photo_path, "rb") as photo:
            bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=text,       
                reply_markup=markup,
                parse_mode="HTML"
            )
    except Exception as e:
        logger.error(f"Ошибка в функции start: {e}")


@bot.callback_query_handler(func=lambda call: call.data == 'about')
def about(call):
    """Раздел 'О проекте'"""
    try:
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("Посмотреть бесплатный урок", callback_data="free_lesson"),
            types.InlineKeyboardButton("Купить курс", callback_data="sub")
        )
        markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))

        about_text = read_text_from_file("texts/about.txt")[:1024]
        safe_edit_message(call.message.chat.id, call.message.message_id, about_text, markup)
    except Exception as e:
        logger.error(f"Ошибка в функции about: {e}")


@bot.callback_query_handler(func=lambda call: call.data == 'free_lesson')
def free_lesson(call):
    """Бесплатный урок"""
    try:
        schedule_reminder(call.from_user.id, SCENARIO_LESSON)
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("Купить курс", callback_data="sub"))
        markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))

        text = read_text_from_file("texts/free_lesson.txt")[:1024]
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_message(call.message.chat.id, text)
        bot.copy_message(call.message.chat.id, from_chat_id=CHANNEL_ID, message_id=5)

        follow_text = read_text_from_file("texts/full_kursis.txt")[:1024]
        bot.send_message(call.message.chat.id, follow_text, reply_markup=markup)
    except Exception as e:
        logger.error(f"Ошибка в функции free_lesson: {e}")


@bot.callback_query_handler(func=lambda call: call.data == "lesson")
def lesson(call):
    """Доступ к урокам в зависимости от подписки"""
    try:
        markup = types.InlineKeyboardMarkup()
        user_id = call.from_user.id
        sub_type = is_subscription_active(user_id)
        schedule_reminder(user_id, SCENARIO_LESSON)
        text = ""

        if sub_type == 0:
            text = read_text_from_file("texts/bad_lesson.txt")
            markup.add(types.InlineKeyboardButton("Посмотреть бесплатный урок", callback_data="free_lesson"))
            markup.add(types.InlineKeyboardButton("Купить курс", callback_data="sub"))
            markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))
        else:
            text = read_text_from_file("texts/good_lesson.txt")
            links = {
                1: ("Площадка (4 урока)", CHANNEL_PLAT),
                2: ("Город (11 уроков)", CHANNEL_CITY),
                3: ("Площадка + Город (15 уроков)", CHANNEL_FULL)
            }
            if sub_type in links:
                title, url = links[sub_type]
                markup.add(types.InlineKeyboardButton(title, url=url))
                markup.add(types.InlineKeyboardButton("Докупить курс", callback_data="sub"))
                markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))
            else:
                text = "Ошибка: неизвестный тип подписки. Перезапустите бота с помощью /start"

        safe_edit_message(call.message.chat.id, call.message.message_id, text, markup)
    except Exception as e:
        logger.error(f"Ошибка в функции lesson: {e}")


@bot.callback_query_handler(func=lambda call: call.data == 'sub')
def sub(call):
    """Выбор подписки"""
    try:
        schedule_reminder(call.from_user.id, SCENARIO_TARIFFS)
        markup = types.InlineKeyboardMarkup()
        for sub_name, (price, num, name) in SUBSCRIPTIONS.items():
            markup.add(types.InlineKeyboardButton(
                text=f"{sub_name} {price}р",
                callback_data=f"sub_{num}"
            ))
        markup.add(types.InlineKeyboardButton("Назад", callback_data='back'))

        text = read_text_from_file("texts/sub.txt")
        safe_edit_message(call.message.chat.id, call.message.message_id, text, markup)
    except Exception as e:
        logger.error(f"Ошибка в функции sub: {e}")
        bot.send_message(call.message.chat.id, "Произошла ошибка при загрузке подписок.")

@bot.message_handler(commands=['sub'])
def sub_command(message):
    """Команда /sub — показывает выбор подписки (как sub(call))"""
    try:
        schedule_reminder(message.from_user.id, SCENARIO_TARIFFS)
        markup = types.InlineKeyboardMarkup()
        for sub_name, (price, num, name) in SUBSCRIPTIONS.items():
            markup.add(types.InlineKeyboardButton(
                text=f"{sub_name} {price}р",
                callback_data=f"sub_{num}"
            ))
        markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))

        text = read_text_from_file("texts/sub.txt")
        bot.send_message(message.chat.id, text, reply_markup=markup)
    except Exception as e:
        logger.error(f"Ошибка в функции sub_command: {e}")



@bot.callback_query_handler(func=lambda call: call.data.startswith("sub_"))
def handle_payment(call):
    """Создание платежа и проверка статуса"""
    try:
        sub_num = int(call.data[len("sub_"):])
        selected_subscription = next(
            (
                (float(price), name)
                for _, (price, number, name) in SUBSCRIPTIONS.items()
                if int(number) == sub_num
            ),
            None,
        )
        if selected_subscription is None:
            raise ValueError(f"Неизвестный номер подписки: {sub_num}")
        price, sub_name = selected_subscription
        user_id = call.from_user.id
        schedule_reminder(user_id, SCENARIO_TARIFFS)

        payment = create_payment(user_id, price, sub_num, sub_name)

        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO payments (user_id, payment_id, status, amount)
                VALUES (?, ?, ?, ?)
            """, (user_id, payment.id, payment.status, price))
            conn.commit()

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("Оплатить", url=payment.confirmation.confirmation_url))
        markup.add(types.InlineKeyboardButton("Сообщить о проблеме", url="https://t.me/alexautotrainer"))
        markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))

        text = (
            f"Сумма к оплате: {price} руб.\n"
            f"Нажмите кнопку ниже для оплаты.\n"
            f"(Обработка до 10 минут)\n\n"
            f"ПОСЛЕ ОПЛАТЫ ДОЖДИТЕСЬ ПОДТВЕРЖДЕНИЯ!"
        )

        safe_edit_message(call.message.chat.id, call.message.message_id, text, markup)

        # Асинхронная проверка статуса платежа
        threading.Thread(
            target=check_payment_status,
            args=(payment.id, user_id, sub_num, sub_name),
            daemon=True
        ).start()

    except Exception as e:
        logger.error(f"Ошибка в функции handle_payment: {e}")


@bot.callback_query_handler(func=lambda call: call.data == "reminder_full_course")
def reminder_full_course(call):
    """Показывает описание полного курса после напоминания."""
    try:
        schedule_reminder(call.from_user.id, SCENARIO_TARIFFS)
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton(
            "Посмотреть программу и цены", callback_data="sub"
        ))
        markup.add(types.InlineKeyboardButton("Назад", callback_data="back"))
        text = read_text_from_file("texts/full_kursis.txt")
        safe_edit_message(call.message.chat.id, call.message.message_id, text, markup)
    except Exception as e:
        logger.error(f"Ошибка при открытии полного курса из напоминания: {e}")


@bot.callback_query_handler(func=lambda call: call.data == "back")
def back(call):
    """Возврат в главное меню"""
    try:
        bot.delete_message(call.message.chat.id, call.message.message_id)
        start(message=call.message, user_id=call.from_user.id)
    except Exception as e:
        logger.error(f"Ошибка команды back: {e}")
