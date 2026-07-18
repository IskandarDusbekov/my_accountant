"""Telefon raqamni normallashtirish (O'zbekiston formati)."""
import re


def normalize_phone(raw):
    """Turli ko'rinishlarni +998XXXXXXXXX ga keltiradi. Xato bo'lsa None.

    Qabul qiladi: '+998 90 123 45 67', '998901234567', '901234567',
    '90 123-45-67' va h.k.
    """
    if not raw:
        return None
    digits = re.sub(r'\D', '', raw)
    if len(digits) == 9:                      # 901234567
        digits = '998' + digits
    if len(digits) == 12 and digits.startswith('998'):
        return '+' + digits
    return None


def phone_display(phone):
    """+998901234567 -> +998 90 123 45 67."""
    if not phone or len(phone) != 13:
        return phone
    return f'{phone[:4]} {phone[4:6]} {phone[6:9]} {phone[9:11]} {phone[11:]}'
