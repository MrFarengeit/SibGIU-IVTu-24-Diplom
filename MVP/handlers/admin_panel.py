# -*- coding: utf-8 -*-

from bot_instance import bot
from telebot import types
from config import ADMINS
from database.db_init import get_connection
from logger_setup import logger
from services.utils import read_text_from_file

import time
from telebot.apihelper import ApiTelegramException

broadcast_state = {}

def admin_only(func):
    """Декоратор для проверки, что команду вызывает админ"""
    def wrapper(call):
        if call.from_user.id in ADMINS:
            func(call)
        else:
            bot.answer_callback_query(call.id, "У вас нет доступа к админ-панели")
    return wrapper


@bot.callback_query_handler(func=lambda call: call.data == 'admin_panel')
@admin_only
def admin_panel(call):
    """Главное меню админ-панели"""
    try:
        bot.delete_message(call.message.chat.id, call.message.message_id)
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("Добавить подписчика", callback_data="invite_sub"),
            types.InlineKeyboardButton("Удалить подписчика", callback_data="delete_sub"),
            types.InlineKeyboardButton("Рассылка", callback_data="broadcast"),
            types.InlineKeyboardButton("О боте", callback_data="about_bot"),
            types.InlineKeyboardButton("Назад", callback_data="back")
        )
        bot.send_message(call.message.chat.id, "Админ-панель", reply_markup=markup, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Ошибка в функции admin_panel: {e}")


# -----------------------------
# Добавление подписки
# -----------------------------
@bot.callback_query_handler(func=lambda call: call.data == 'invite_sub')
@admin_only
def invite_sub(call):
    try:
        msg = bot.send_message(
            call.message.chat.id,
            "Укажи пользователя, которого хочешь добавить (его ID).\n\n"
            "Чтобы узнать ID пользователя - используйте бота @TheGetAnyID_bot"
        )
        bot.register_next_step_handler(msg, get_user_id_for_subscription)
    except Exception as e:
        logger.error(f"Ошибка в функции invite_sub: {e}")


def get_user_id_for_subscription(message):
    """Получение ID пользователя для добавления подписки"""
    try:
        user_id = int(message.text)
        msg = bot.send_message(
            message.chat.id,
            "Укажи номер подписки:\n1 - Площадка\n2 - Город\n3 - Площадка + Город"
        )
        bot.register_next_step_handler(msg, set_subscription_for_user, user_id)
    except ValueError:
        bot.send_message(message.chat.id, "Неверный ID. Введи число.")
    except Exception as e:
        logger.error(f"Ошибка: {e}")


def set_subscription_for_user(message, user_id):
    """Установка подписки для пользователя"""
    try:
        subscription = int(message.text)
        if subscription not in [1, 2, 3]:
            bot.send_message(message.chat.id, "Неверный номер подписки. Используй 1, 2 или 3.")
            return
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO subscriptions (user_id, subscription) VALUES (?, ?)",
                (user_id, subscription)
            )
            conn.commit()
        bot.send_message(message.chat.id, f"Пользователь {user_id} добавлен с подпиской {subscription}!")
        logger.info(f"Админ {message.from_user.id} добавил подписку {subscription} пользователю {user_id}")
    except ValueError:
        bot.send_message(message.chat.id, "Номер подписки должен быть числом.")
    except Exception as e:
        logger.error(f"Ошибка: {e}")


# -----------------------------
# Удаление подписки
# -----------------------------
@bot.callback_query_handler(func=lambda call: call.data == 'delete_sub')
@admin_only
def delete_sub(call):
    try:
        msg = bot.send_message(
            call.message.chat.id,
            "Укажи пользователя, которого хочешь удалить (его ID).\n\n"
            "Чтобы узнать ID пользователя - используйте бота @TheGetAnyID_bot"
        )
        bot.register_next_step_handler(msg, remove_user_from_db)
    except Exception as e:
        bot.send_message(call.message.chat.id, f"Ошибка: {e}")


def remove_user_from_db(message):
    """Удаляет подписку пользователя из базы"""
    try:
        user_id = int(message.text)
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM subscriptions WHERE user_id = ?", (user_id,))
            conn.commit()
        bot.send_message(message.chat.id, f"Пользователь {user_id} удален из базы!")
        logger.info(f"Админ {message.from_user.id} удалил пользователя {user_id} из базы")
    except ValueError:
        bot.send_message(message.chat.id, "ID должен быть числом.")
    except Exception as e:
        bot.send_message(message.chat.id, f"Ошибка при удалении пользователя: {e}")


# -----------------------------
# Рассылка
# -----------------------------
@bot.callback_query_handler(func=lambda call: call.data == 'broadcast')
@admin_only
def broadcast_menu(call):
    """Меню выбора аудитории для рассылки"""
    try:
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(
            types.InlineKeyboardButton("✅ Только с подпиской", callback_data="broadcast_to_sub"),
            types.InlineKeyboardButton("❌ Без подписки", callback_data="broadcast_to_nosub"),
            types.InlineKeyboardButton("👥 Всем", callback_data="broadcast_to_all"),
            types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_panel"),
        )
        bot.send_message(call.message.chat.id, "Кому делаем рассылку?", reply_markup=markup)
    except Exception as e:
        logger.error(f"Ошибка в broadcast_menu: {e}")


def _set_broadcast_target(call, target: str):
    """Сохраняем выбор аудитории и просим отправить сообщение для рассылки"""
    admin_id = call.from_user.id
    broadcast_state[admin_id] = {
        'step': 'await_content',
        'filter': target,  # 'sub' | 'nosub' | 'all'
        'src_chat_id': None,
        'src_message_id': None,
    }

    bot.send_message(
        call.message.chat.id,
        "Ок! Теперь отправь сообщение для рассылки.\n"
        "Поддерживаются текст, стикеры, фото, видео и т.д.\n\n"
        "Отменить можно командой /cancel",
    )


@bot.callback_query_handler(func=lambda call: call.data in {'broadcast_to_sub', 'broadcast_to_nosub', 'broadcast_to_all'})
@admin_only
def broadcast_target_selected(call):
    try:
        mapping = {
            'broadcast_to_sub': 'sub',
            'broadcast_to_nosub': 'nosub',
            'broadcast_to_all': 'all',
        }
        _set_broadcast_target(call, mapping[call.data])
    except Exception as e:
        logger.error(f"Ошибка в broadcast_target_selected: {e}")


@bot.message_handler(
    func=lambda m: (m.from_user and m.from_user.id in ADMINS and broadcast_state.get(m.from_user.id, {}).get('step') == 'await_content'),
    content_types=['text', 'sticker', 'photo', 'video', 'document', 'animation', 'voice', 'audio', 'video_note']
)
def broadcast_capture_content(message):
    """Ловим сообщение админа для рассылки (включая стикеры)"""
    try:
        admin_id = message.from_user.id

        # отмена
        if message.content_type == 'text' and message.text and message.text.strip().lower() == '/cancel':
            broadcast_state.pop(admin_id, None)
            bot.send_message(message.chat.id, "Рассылка отменена.")
            return

        st = broadcast_state.get(admin_id)
        if not st:
            return

        st['src_chat_id'] = message.chat.id
        st['src_message_id'] = message.message_id
        st['step'] = 'await_confirm'

        bot.send_message(message.chat.id, "Вот как это будет выглядеть:")
        bot.copy_message(message.chat.id, message.chat.id, message.message_id)

        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("✅ Подтвердить", callback_data="broadcast_confirm"),
            types.InlineKeyboardButton("❌ Отмена", callback_data="broadcast_cancel"),
        )
        bot.send_message(message.chat.id, "Запускаем рассылку?", reply_markup=markup)
    except Exception as e:
        logger.error(f"Ошибка в broadcast_capture_content: {e}")


@bot.callback_query_handler(func=lambda call: call.data in {'broadcast_confirm', 'broadcast_cancel'})
@admin_only
def broadcast_confirm_or_cancel(call):
    admin_id = call.from_user.id
    try:
        if call.data == 'broadcast_cancel':
            broadcast_state.pop(admin_id, None)
            bot.send_message(call.message.chat.id, "Рассылка отменена.")
            return

        st = broadcast_state.get(admin_id)
        if not st or st.get('step') != 'await_confirm':
            bot.send_message(call.message.chat.id, "Нечего подтверждать. Начни заново из админ-панели.")
            return

        # Собираем аудиторию
        with get_connection() as conn:
            cursor = conn.cursor()

            if st['filter'] == 'sub':
                cursor.execute("SELECT user_id FROM subscriptions WHERE subscription > 0")
            elif st['filter'] == 'nosub':
                cursor.execute("SELECT user_id FROM subscriptions WHERE subscription = 0")
            else:
                cursor.execute("SELECT user_id FROM subscriptions")

            recipients = [row[0] for row in cursor.fetchall()]

        if not recipients:
            bot.send_message(call.message.chat.id, "Получателей не найдено (таблица subscriptions пустая).")
            broadcast_state.pop(admin_id, None)
            return

        bot.send_message(call.message.chat.id, f"Ок, отправляю {len(recipients)} пользователям...")

        ok_cnt = 0
        fail_cnt = 0

        for uid in recipients:
            try:
                bot.copy_message(uid, st['src_chat_id'], st['src_message_id'])
                ok_cnt += 1
                time.sleep(0.05)  # чуть-чуть, чтобы не упереться в лимиты
            except ApiTelegramException as e:
                # Обработка 429 Too Many Requests
                try:
                    if getattr(e, 'error_code', None) == 429:
                        retry_after = None
                        if hasattr(e, 'result_json') and isinstance(e.result_json, dict):
                            retry_after = (e.result_json.get('parameters') or {}).get('retry_after')
                        if retry_after:
                            time.sleep(int(retry_after) + 1)
                            bot.copy_message(uid, st['src_chat_id'], st['src_message_id'])
                            ok_cnt += 1
                            continue
                except Exception:
                    pass
                fail_cnt += 1
            except Exception:
                fail_cnt += 1

        bot.send_message(call.message.chat.id, f"Готово! Успешно: {ok_cnt}, ошибок: {fail_cnt}.")
        logger.info(f"Рассылка: admin={admin_id}, filter={st['filter']}, ok={ok_cnt}, fail={fail_cnt}")

    except Exception as e:
        logger.error(f"Ошибка в broadcast_confirm_or_cancel: {e}")
        bot.send_message(call.message.chat.id, f"Ошибка при рассылке: {e}")
    finally:
        broadcast_state.pop(admin_id, None)


# -----------------------------
# О боте
# -----------------------------
@bot.callback_query_handler(func=lambda call: call.data == 'about_bot')
def about_bot(call):
    try:
        markup = types.InlineKeyboardMarkup()
        text = read_text_from_file("texts/mrfarengeit.txt")
        gif_url = "https://media1.tenor.com/m/X_KU8103WnwAAAAd/evernight-honkai.gif"

        bot.send_animation(
            call.message.chat.id,
            gif_url,
            caption=text
        )
        admin_panel(call)
    except Exception as e:
        bot.send_message(call.message.chat.id, "Ошибка: описание бота слишком крутое, его не трогайте")
        logger.error(f"Ошибка: {e}")
