"""Login urinishlarini cheklash (brute-force himoyasi).

Django cache orqali (username+IP kaliti bo'yicha) muvaffaqiyatsiz urinishlar
sanaladi; LOGIN_MAX_ATTEMPTS dan oshsa LOGIN_LOCKOUT_SECONDS ga bloklanadi.
Eslatma: standart LocMem cache bitta jarayon uchun; ko'p ishchili serverda
umumiy cache (Redis) tavsiya etiladi.
"""
from django.conf import settings
from django.core.cache import cache


def _key(username, ip):
    return f'login_fail:{(username or "").lower()}:{ip or "-"}'


def client_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def is_locked(username, ip):
    count = cache.get(_key(username, ip), 0)
    return count >= settings.LOGIN_MAX_ATTEMPTS


def record_failure(username, ip):
    key = _key(username, ip)
    count = cache.get(key, 0) + 1
    cache.set(key, count, timeout=settings.LOGIN_LOCKOUT_SECONDS)
    return count


def reset(username, ip):
    cache.delete(_key(username, ip))


def remaining_attempts(username, ip):
    count = cache.get(_key(username, ip), 0)
    return max(settings.LOGIN_MAX_ATTEMPTS - count, 0)
