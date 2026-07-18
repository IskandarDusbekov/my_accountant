"""Telegram Bot API bilan ishlash uchun yengil wrapper (requests orqali)."""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

API_BASE = 'https://api.telegram.org/bot{token}/{method}'


def _token():
    return settings.TELEGRAM_BOT_TOKEN


def is_configured():
    return bool(_token())


def call(method, request_timeout=20, **params):
    """Telegram API metodini chaqiradi. Token yo'q bo'lsa None qaytaradi.

    request_timeout — HTTP (connect, read) timeout. Long-polling'da bu
    Telegram long-poll timeout'idan uzunroq bo'lishi kerak.
    """
    if not is_configured():
        logger.warning('TELEGRAM_BOT_TOKEN sozlanmagan — %s o\'tkazib yuborildi', method)
        return None
    url = API_BASE.format(token=_token(), method=method)
    try:
        resp = requests.post(url, json=params, timeout=(10, request_timeout))
        data = resp.json()
        if not data.get('ok'):
            logger.error('Telegram API xatosi (%s): %s', method, data)
        return data
    except requests.RequestException as exc:
        logger.error('Telegram so\'rovi muvaffaqiyatsiz (%s): %s', method, exc)
        return None


def send_message(chat_id, text, **kwargs):
    """Foydalanuvchiga xabar yuboradi (HTML formatida)."""
    if not chat_id:
        return None
    return call(
        'sendMessage',
        chat_id=chat_id,
        text=text,
        parse_mode='HTML',
        disable_web_page_preview=True,
        **kwargs,
    )


def answer_callback(callback_query_id, text=''):
    """Inline tugma bosilganda Telegram'ga javob (loading holatini yopadi)."""
    return call('answerCallbackQuery', callback_query_id=callback_query_id, text=text)


def get_updates(offset=None, timeout=30):
    """Long-polling orqali yangi xabarlarni oladi (bot management command'i uchun).

    HTTP read timeout long-poll timeout'dan 10s uzunroq qilinadi, aks holda
    Telegram javob bermasidan requests uziladi.
    """
    return call(
        'getUpdates',
        request_timeout=timeout + 10,
        offset=offset,
        timeout=timeout,
    )
