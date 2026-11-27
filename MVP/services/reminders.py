# -*- coding: utf-8 -*-

import itertools
import threading

from telebot import types

from bot_instance import bot
from database.db_queries import is_subscription_active
from logger_setup import logger


REMINDER_DELAY_SECONDS = 24 * 60 * 60  # 24 часа после последнего релевантного действия

SCENARIO_STARTED = "started"
SCENARIO_LESSON = "lesson"
SCENARIO_TARIFFS = "tariffs"

_lock = threading.RLock()
_pending_reminders = {}
_generation_counter = itertools.count(1)


def cancel_reminder(user_id):
    """Отменяет ожидающее напоминание пользователя без обращения к БД."""
    with _lock:
        pending = _pending_reminders.pop(user_id, None)
        if pending:
            pending[0].cancel()


def _reminder_content(scenario):
    markup = types.InlineKeyboardMarkup()

    if scenario == SCENARIO_STARTED:
        text = (
            "Хочешь посмотреть, как я объясняю задания по вождению?\n\n"
            "Оставил здесь короткий фрагмент урока. Посмотри, чтобы понять, "
            "подходит ли тебе такой формат."
        )
        markup.add(types.InlineKeyboardButton(
            "Посмотреть бесплатный урок", callback_data="free_lesson"
        ))
    elif scenario == SCENARIO_LESSON:
        text = (
            "Если пока не знаешь, с чего начать, вспомни последнее вождение. "
            "На каком задании чаще всего нужна была подсказка?\n\n"
            "▫️Если сложнее на парковке, начни с «Площадки».\n"
            "▫️Если теряешься в потоке и хочешь разобрать задания на дороге, "
            "выбирай «Город».\n\n"
            "А если хочешь повторить всю программу перед экзаменом, "
            "в полном курсе есть оба блока."
        )
        markup.add(types.InlineKeyboardButton(
            "Посмотреть программу и цены", callback_data="sub"
        ))
    elif scenario == SCENARIO_TARIFFS:
        text = (
            "Если хочешь повторить и парковку, и задания в городе, в полном "
            "курсе собраны все 15 разборов.\n\n"
            "Начни с задания, на котором пока нужна подсказка инструктора. "
            "В уроке покажу, куда смотреть и что делать по шагам.\n\n"
            "А на следующем вождении сможешь попросить инструктора повторить "
            "это задание вместе 👌🏼"
        )
        markup.add(types.InlineKeyboardButton(
            "Посмотреть полный курс", callback_data="reminder_full_course"
        ))
    else:
        raise ValueError("Неизвестный сценарий напоминания")

    return text, markup


def _send_reminder(user_id, scenario, generation):
    with _lock:
        pending = _pending_reminders.get(user_id)
        if not pending or pending[1] != generation:
            return
        _pending_reminders.pop(user_id, None)

    # Успешная или вручную выданная подписка означает, что напоминать не нужно.
    if is_subscription_active(user_id) > 0:
        return

    try:
        text, markup = _reminder_content(scenario)
        bot.send_message(user_id, text, reply_markup=markup)
        logger.info("Отправлено напоминание сценария %s пользователю %s", scenario, user_id)
    except Exception as exc:
        logger.warning("Не удалось отправить напоминание пользователю %s: %s", user_id, exc)


def schedule_reminder(user_id, scenario):
    """Заменяет прежний таймер одним новым напоминанием через 24 часа."""
    if scenario not in (SCENARIO_STARTED, SCENARIO_LESSON, SCENARIO_TARIFFS):
        raise ValueError("Неизвестный сценарий напоминания")

    if is_subscription_active(user_id) > 0:
        cancel_reminder(user_id)
        return

    with _lock:
        previous = _pending_reminders.pop(user_id, None)
        if previous:
            previous[0].cancel()

        generation = next(_generation_counter)
        timer = threading.Timer(
            REMINDER_DELAY_SECONDS,
            _send_reminder,
            args=(user_id, scenario, generation),
        )
        timer.daemon = True
        _pending_reminders[user_id] = (timer, generation)
        timer.start()

