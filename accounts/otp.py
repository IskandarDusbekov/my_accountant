"""Email tasdiqlash uchun OTP kodlarini yaratish va tekshirish (5-bosqich)."""
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import OTPCode


def generate_code():
    """6 xonali xavfsiz tasodifiy kod."""
    return f'{secrets.randbelow(1_000_000):06d}'


def can_resend(user, purpose=OTPCode.Purpose.EMAIL_VERIFY):
    """Qayta yuborish uchun kutish muddati tugaganmi?"""
    last = (
        OTPCode.objects.filter(user=user, purpose=purpose)
        .order_by('-created_at')
        .first()
    )
    if not last:
        return True
    elapsed = (timezone.now() - last.created_at).total_seconds()
    return elapsed >= settings.OTP_RESEND_COOLDOWN


def create_otp(user, purpose=OTPCode.Purpose.EMAIL_VERIFY):
    """Yangi OTP yaratadi va eski ishlatilmaganlarini bekor qiladi."""
    OTPCode.objects.filter(
        user=user, purpose=purpose, is_used=False
    ).update(is_used=True)

    code = generate_code()
    OTPCode.objects.create(
        user=user,
        code=code,
        purpose=purpose,
        expires_at=timezone.now() + timedelta(seconds=settings.OTP_TTL_SECONDS),
    )
    return code


def verify_otp(user, code, purpose=OTPCode.Purpose.EMAIL_VERIFY):
    """Kodni tekshiradi. Natija: (ok: bool, reason: str).

    reason: 'ok' | 'none' (kod yo'q/muddati o'tgan) | 'wrong' (noto'g'ri) |
            'too_many' (urinishlar tugadi). Maksimal urinish OTP_MAX_ATTEMPTS.
    """
    otp = (
        OTPCode.objects.filter(user=user, purpose=purpose, is_used=False)
        .order_by('-created_at')
        .first()
    )
    if otp is None or otp.is_expired:
        return False, 'none'
    if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
        otp.is_used = True
        otp.save(update_fields=['is_used'])
        return False, 'too_many'
    if otp.code != str(code).strip():
        otp.attempts += 1
        fields = ['attempts']
        if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
            otp.is_used = True
            fields.append('is_used')
        otp.save(update_fields=fields)
        return False, 'wrong'
    otp.is_used = True
    otp.save(update_fields=['is_used'])
    return True, 'ok'
