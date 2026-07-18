"""Markaziy Bank (cbu.uz) valyuta kurslari bilan ishlash.

Veb so'rovlar tezligini saqlash uchun kurs faqat DB'dan o'qiladi (`latest`).
Yangilash `refresh` orqali (management command / cron) yoki birinchi marta
`ensure_fresh` orqali amalga oshiriladi.
"""
import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation

import requests
from django.utils import timezone

from .models import ExchangeRate

logger = logging.getLogger(__name__)

CBU_URL = 'https://cbu.uz/uz/arkhiv-kursov-valyut/json/{code}/'


def latest(code='USD'):
    """DB'dagi eng so'nggi kurs (tarmoqsiz, tez)."""
    return ExchangeRate.objects.filter(code=code).order_by('-date').first()


def _parse_date(value):
    for fmt in ('%d.%m.%Y', '%Y-%m-%d'):
        try:
            return datetime.strptime(value, fmt).date()
        except (ValueError, TypeError):
            continue
    return timezone.localdate()


def refresh(code='USD'):
    """cbu.uz'dan kursni oladi va DB'ga yozadi. Xatoda None."""
    try:
        resp = requests.get(CBU_URL.format(code=code), timeout=10)
        data = resp.json()
        if not data:
            return None
        item = data[0]
        rate = Decimal(str(item['Rate']))
        diff = Decimal(str(item.get('Diff') or '0'))
        d = _parse_date(item.get('Date'))
    except (requests.RequestException, ValueError, KeyError, InvalidOperation) as exc:
        logger.error('Kursni olishda xato (%s): %s', code, exc)
        return None

    obj, _ = ExchangeRate.objects.update_or_create(
        code=code, date=d, defaults={'rate': rate, 'diff': diff},
    )
    return obj


def ensure_fresh(code='USD'):
    """Bugungi kurs bo'lmasa bir marta yangilashga urinadi (fallback: eski)."""
    obj = latest(code)
    if obj and obj.date >= timezone.localdate():
        return obj
    return refresh(code) or obj


def to_uzs(amount, code):
    """Berilgan valyutadagi summani taxminan so'mga o'giradi. Kurs yo'q bo'lsa None."""
    if code == 'UZS':
        return amount
    r = latest(code)
    if not r:
        return None
    return amount * r.rate
