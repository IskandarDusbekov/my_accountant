"""Email va Telegram bildirishnomalari uchun yuqori darajali xizmatlar."""
import logging

from django.conf import settings
from django.core.mail import send_mail

from . import telegram

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
def send_email(subject, message, to_email):
    """Bitta manzilga email yuboradi. Manzil bo'sh bo'lsa e'tibor bermaydi."""
    if not to_email:
        return False
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to_email],
            fail_silently=False,
        )
        return True
    except Exception as exc:  # noqa: BLE001
        logger.error('Email yuborishda xato (%s): %s', to_email, exc)
        return False


def send_otp_telegram(user, code, purpose='Tasdiqlash'):
    """OTP kodni foydalanuvchining Telegramiga yuboradi."""
    if not user.telegram_chat_id:
        return False
    return bool(telegram.send_message(
        user.telegram_chat_id,
        f"🔐 <b>{purpose} kodi:</b> <code>{code}</code>\n"
        f"Kod 5 daqiqa amal qiladi. Hech kimga bermang!",
    ))


def send_otp_email(user, code):
    subject = 'MyHisobchi — tasdiqlash kodi'
    message = (
        f"Assalomu alaykum, {user.first_name or user.username}!\n\n"
        f"Emailingizni tasdiqlash uchun kod: {code}\n\n"
        f"Kod {settings.OTP_TTL_SECONDS // 60} daqiqa amal qiladi.\n"
        f"Agar bu siz bo'lmasangiz, xabarni e'tiborsiz qoldiring."
    )
    return send_email(subject, message, user.email)


def send_welcome_email(user):
    subject = 'MyHisobchi — xush kelibsiz!'
    message = (
        f"Assalomu alaykum, {user.first_name or user.username}!\n\n"
        f"Siz MyHisobchi tizimida ro'yxatdan o'tdingiz. "
        f"Hisobingiz administrator tomonidan tasdiqlangach tizimga kira olasiz.\n\n"
        f"Hurmat bilan, MyHisobchi jamoasi."
    )
    return send_email(subject, message, user.email)


def send_approval_email(user):
    subject = 'MyHisobchi — hisobingiz tasdiqlandi ✅'
    message = (
        f"Assalomu alaykum, {user.first_name or user.username}!\n\n"
        f"Hisobingiz tasdiqlandi. Endi tizimga kirishingiz mumkin:\n"
        f"{settings.SITE_URL}\n\n"
        f"Hurmat bilan, MyHisobchi jamoasi."
    )
    ok = send_email(subject, message, user.email)
    # Telegram ulangan bo'lsa, u yerga ham yuboramiz
    if user.telegram_chat_id:
        telegram.send_message(
            user.telegram_chat_id,
            '✅ <b>Hisobingiz tasdiqlandi!</b>\nEndi tizimga kira olasiz.',
        )
    return ok


# ---------------------------------------------------------------------------
# Telegram
# ---------------------------------------------------------------------------
def notify_new_login(user, ip_address):
    """Yangi kirish haqida Telegram orqali xavfsizlik ogohlantirishi."""
    if not user.telegram_chat_id:
        return
    telegram.send_message(
        user.telegram_chat_id,
        f"🔓 <b>Hisobingizga yangi kirish</b>\n"
        f"IP: <code>{ip_address or 'nomaʼlum'}</code>\n"
        f"Agar bu siz bo'lmasangiz, parolingizni almashtiring.",
    )


# ---------------------------------------------------------------------------
# Qarz daftari hodisalari
# ---------------------------------------------------------------------------
def _fmt(amount):
    return f'{amount:,.0f}'.replace(',', ' ')


def _tg(user, text):
    if user and getattr(user, 'telegram_chat_id', ''):
        telegram.send_message(user.telegram_chat_id, text)


def _other_party(contact, actor):
    """Kontakt bo'yicha actor bo'lmagan ikkinchi tomon (ulangan bo'lsa)."""
    if contact.link_status != 'accepted' or not contact.linked_user_id:
        return None
    if actor.id == contact.user_id:
        return contact.linked_user
    if actor.id == contact.linked_user_id:
        return contact.user
    return None


def notify_debt_entry(contact, entry, actor):
    """Operatsiya qo'shilganda ikkinchi tomonga xabar."""
    other = _other_party(contact, actor)
    if other is None:
        return
    # 'gave' egasi berdi degani; qarshi tomon uchun bu "oldingiz" bo'ladi
    if entry.direction == 'gave':
        action = 'qarz berildi' if other.id == contact.user_id else 'sizga qarz berildi'
    else:
        action = 'qarz qaytarildi'
    _tg(other,
        f"🧾 <b>Yangi qarz operatsiyasi</b>\n"
        f"{actor} tomonidan {action}.\n"
        f"Summa: {_fmt(entry.amount)} {entry.currency}\n"
        f"Sana: {entry.date:%d.%m.%Y}")


def notify_link_request(contact, target, actor):
    _tg(target,
        f"🔗 <b>Qarz hisobiga ulanish so'rovi</b>\n"
        f"{actor} sizni \"{contact.name}\" hisobiga ulamoqchi.\n"
        f"Ilovadagi Qarzlar bo'limidan tasdiqlang.")


def notify_link_accepted(contact, acceptor):
    _tg(contact.user,
        f"✅ <b>Ulanish qabul qilindi</b>\n"
        f"{acceptor} \"{contact.name}\" hisobiga ulandi.")


def notify_settle_request(contact, other, actor):
    _tg(other,
        f"🤝 <b>Hisobni uzish so'rovi</b>\n"
        f"{actor} \"{contact.name}\" bo'yicha hisobni yopmoqchi.\n"
        f"Ilovadan tasdiqlang.")


def notify_settle_confirmed(contact, confirmer):
    _tg(contact.user,
        f"✅ <b>Hisob uzildi</b>\n"
        f"\"{contact.name}\" bo'yicha hisob-kitob yopildi.")
