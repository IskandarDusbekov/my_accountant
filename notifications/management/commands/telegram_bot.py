"""Telegram botni long-polling rejimida ishga tushiradi.

Ishlatish:
    python manage.py telegram_bot

Buyruqlar: /start <token>, /balance, /kurs, /add, /help.
Inline tugmalar orqali tezkor daromad/xarajat qo'shish mumkin.
"""
import re
import time
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts import otp as otp_service
from accounts.models import OTPCode, User
from accounts.utils import normalize_phone
from dashboard import services as dash
from finance.models import Currency, Expense, Income
from notifications import telegram


def _fmt(amount):
    return f'{amount:,.0f}'.replace(',', ' ')


MENU_KB = {'inline_keyboard': [
    [{'text': '➕ Daromad', 'callback_data': 'add_income'},
     {'text': '➖ Xarajat', 'callback_data': 'add_expense'}],
    [{'text': '💰 Balans', 'callback_data': 'balance'},
     {'text': '💵 Kurs', 'callback_data': 'kurs'}],
]}

# Telefon raqamni ulashish tugmasi (reply keyboard)
CONTACT_KB = {
    'keyboard': [[{'text': '📱 Raqamni ulashish', 'request_contact': True}]],
    'resize_keyboard': True, 'one_time_keyboard': True,
}
REMOVE_KB = {'remove_keyboard': True}


def _parse_entry(text):
    """'50000', '10 usd taksi', '25 000 obed' -> (Decimal, currency, note)."""
    m = re.match(r"^\s*([\d\s.,]*\d)\s*(usd|\$|uzs|so'?m)?\s*(.*)$", text, re.I)
    if not m:
        return None
    num = m.group(1).replace(' ', '').replace(',', '')
    try:
        amount = Decimal(num)
    except (InvalidOperation, ValueError):
        return None
    if amount <= 0:
        return None
    tok = (m.group(2) or '').lower()
    currency = Currency.USD if tok in ('usd', '$') else Currency.UZS
    note = m.group(3).strip()
    return amount, currency, note


class Command(BaseCommand):
    help = 'Telegram botni long-polling rejimida ishga tushiradi'

    def handle(self, *args, **options):
        if not telegram.is_configured():
            self.stderr.write(self.style.ERROR(
                'TELEGRAM_BOT_TOKEN sozlanmagan. .env ga qo\'shing.'
            ))
            return

        self.stdout.write(self.style.SUCCESS('Telegram bot ishga tushdi. Ctrl+C bilan to\'xtating.'))
        self._state = {}  # {chat_id: 'income'|'expense'} — tezkor qo'shish holati
        offset = None
        while True:
            try:
                data = telegram.get_updates(offset=offset, timeout=30)
                if not data or not data.get('ok'):
                    time.sleep(3)
                    continue
                for update in data['result']:
                    offset = update['update_id'] + 1
                    self._handle_update(update)
            except KeyboardInterrupt:
                self.stdout.write('\nTo\'xtatildi.')
                break
            except Exception as exc:  # noqa: BLE001
                self.stderr.write(f'Xato: {exc}')
                time.sleep(3)

    def _handle_update(self, update):
        callback = update.get('callback_query')
        if callback:
            self._handle_callback(callback)
            return

        message = update.get('message') or update.get('edited_message')
        if not message:
            return
        chat_id = str(message['chat']['id'])

        # Telefon raqam ulashildi (registratsiya/tasdiqlash)
        if message.get('contact'):
            self._handle_contact(message, chat_id)
            return

        text = (message.get('text') or '').strip()

        if text.startswith('/start'):
            self._state.pop(chat_id, None)
            self._cmd_start(chat_id, text)
        elif text.startswith('/balance'):
            self._cmd_balance(chat_id)
        elif text.startswith('/kurs'):
            self._cmd_kurs(chat_id)
        elif text.startswith(('/add', '/menu')):
            self._show_menu(chat_id)
        elif text.startswith('/help'):
            self._cmd_help(chat_id)
        elif chat_id in self._state:
            self._finish_add(chat_id, text)
        else:
            self._show_menu(chat_id, "Buyruqni tushunmadim. Tugmani tanlang yoki /help yozing.")

    def _handle_callback(self, callback):
        chat_id = str(callback['message']['chat']['id'])
        data = callback.get('data', '')
        telegram.answer_callback(callback['id'])
        if data == 'add_income':
            self._state[chat_id] = 'income'
            telegram.send_message(chat_id, "➕ <b>Daromad</b> summasini yuboring.\nMasalan: <code>500000</code> yoki <code>100 usd ish haqi</code>")
        elif data == 'add_expense':
            self._state[chat_id] = 'expense'
            telegram.send_message(chat_id, "➖ <b>Xarajat</b> summasini yuboring.\nMasalan: <code>50000 taksi</code> yoki <code>20 usd</code>")
        elif data == 'balance':
            self._cmd_balance(chat_id)
        elif data == 'kurs':
            self._cmd_kurs(chat_id)

    def _show_menu(self, chat_id, text=None):
        user = User.objects.filter(telegram_chat_id=chat_id).first()
        if user is None:
            telegram.send_message(chat_id, "Avval hisobingizni ulang (saytdagi Telegram bo'limi).")
            return
        telegram.send_message(chat_id, text or "Nima qilamiz?", reply_markup=MENU_KB)

    def _finish_add(self, chat_id, text):
        kind = self._state.pop(chat_id, None)
        user = User.objects.filter(telegram_chat_id=chat_id).first()
        if user is None or kind is None:
            return
        parsed = _parse_entry(text)
        if parsed is None:
            telegram.send_message(chat_id, "Summani tushunmadim. Masalan: <code>50000</code>")
            return
        amount, currency, note = parsed
        model = Income if kind == 'income' else Expense
        model.objects.create(
            user=user, amount=amount, currency=currency,
            date=timezone.localdate(), note=note,
        )
        sign = '➕' if kind == 'income' else '➖'
        word = 'Daromad' if kind == 'income' else 'Xarajat'
        telegram.send_message(
            chat_id,
            f"{sign} <b>{word} qo'shildi</b>\n{_fmt(amount)} {currency}"
            f"{(' · ' + note) if note else ''}",
            reply_markup=MENU_KB,
        )

    def _cmd_start(self, chat_id, text):
        parts = text.split(maxsplit=1)
        token = parts[1].strip() if len(parts) > 1 else ''

        # Ro'yxatdan o'tish / tasdiqlash — raqam ulashishni so'raymiz
        if token in ('', 'reg', 'verify'):
            existing = User.objects.filter(telegram_chat_id=chat_id).first()
            if existing:
                telegram.send_message(
                    chat_id,
                    f"👋 Salom, {existing.first_name or existing.username}!",
                    reply_markup=MENU_KB,
                )
                return
            telegram.send_message(
                chat_id,
                "👋 <b>MyHisobchi botiga xush kelibsiz!</b>\n\n"
                "Ro'yxatdan o'tishni yakunlash va telefoningizni tasdiqlash uchun "
                "pastdagi <b>«📱 Raqamni ulashish»</b> tugmasini bosing.\n\n"
                "⚠️ Faqat <b>o'z</b> raqamingizni ulashing.",
                reply_markup=CONTACT_KB,
            )
            return

        # Aks holda — eski havola-token orqali ulash
        user = User.objects.filter(telegram_link_token=token).first()
        if user is None:
            telegram.send_message(chat_id, "❌ Havola yaroqsiz yoki eskirgan.")
            return
        user.telegram_chat_id = chat_id
        user.save(update_fields=['telegram_chat_id'])
        telegram.send_message(
            chat_id,
            f"✅ <b>Ulandi!</b>\nSalom, {user.first_name or user.username}.",
            reply_markup=MENU_KB,
        )

    def _handle_contact(self, message, chat_id):
        contact = message['contact']
        sender_id = message.get('from', {}).get('id')

        # XAVFSIZLIK: faqat o'z raqamini ulashishga ruxsat
        if contact.get('user_id') != sender_id:
            telegram.send_message(
                chat_id,
                "❌ Iltimos, boshqa birovnikini emas, <b>o'z</b> raqamingizni ulashing.",
                reply_markup=CONTACT_KB,
            )
            return

        phone = normalize_phone(contact.get('phone_number', ''))
        if not phone:
            telegram.send_message(chat_id, "❌ Raqamni o'qib bo'lmadi.", reply_markup=REMOVE_KB)
            return

        # Tasdiqlanmagan (ro'yxatdan o'tayotgan) foydalanuvchi
        pending = (
            User.objects.filter(phone=phone, phone_verified=False)
            .order_by('-date_joined').first()
        )
        if pending is not None:
            pending.telegram_chat_id = str(chat_id)
            pending.save(update_fields=['telegram_chat_id'])
            code = otp_service.create_otp(pending, OTPCode.Purpose.PHONE_VERIFY)
            telegram.send_message(
                chat_id,
                f"🔐 Tasdiqlash kodingiz: <code>{code}</code>\n"
                f"Uni saytdagi maydonga kiriting. Kod 5 daqiqa amal qiladi.",
                reply_markup=REMOVE_KB,
            )
            return

        # Allaqachon tasdiqlangan — Telegramni ulaymiz (qayta ulanish)
        verified = User.objects.filter(phone=phone, phone_verified=True).first()
        if verified is not None:
            verified.telegram_chat_id = str(chat_id)
            verified.save(update_fields=['telegram_chat_id'])
            telegram.send_message(
                chat_id, "✅ Telegram hisobingizga ulandi.", reply_markup=MENU_KB,
            )
            return

        telegram.send_message(
            chat_id,
            "Bu raqam bilan ro'yxatdan o'tish topilmadi.\n"
            "Avval saytda ro'yxatdan o'ting, so'ng bu yerga qayting.",
            reply_markup=REMOVE_KB,
        )

    def _cmd_balance(self, chat_id):
        user = User.objects.filter(telegram_chat_id=chat_id).first()
        if user is None:
            telegram.send_message(chat_id, "Avval hisobingizni ulang (/start).")
            return
        s = dash.dashboard_stats(user)
        blocks = []
        for c in s['per_currency']:
            blocks.append(
                f"<b>{c['symbol']}</b>\n"
                f"💰 Balans: {_fmt(c['balance'])}\n"
                f"📈 Shu oy daromad: {_fmt(c['month_income'])}\n"
                f"📉 Shu oy xarajat: {_fmt(c['month_expense'])}\n"
                f"🤝 Olinadigan: {_fmt(c['receivable'])}\n"
                f"🧾 To'lanadigan: {_fmt(c['payable'])}"
            )
        telegram.send_message(chat_id, "\n\n".join(blocks) or "Ma'lumot yo'q.")

    def _cmd_kurs(self, chat_id):
        from finance import rates
        r = rates.ensure_fresh('USD')
        if not r:
            telegram.send_message(chat_id, "Kurs hozircha mavjud emas.")
            return
        arrow = '📈' if r.diff > 0 else ('📉' if r.diff < 0 else '')
        telegram.send_message(
            chat_id,
            f"💵 <b>Markaziy Bank kursi</b>\n"
            f"1 USD = {_fmt(r.rate)} so'm {arrow}\n"
            f"Sana: {r.date:%d.%m.%Y}",
        )

    def _cmd_help(self, chat_id):
        telegram.send_message(
            chat_id,
            "<b>Buyruqlar:</b>\n"
            "/add — daromad yoki xarajat qo'shish\n"
            "/balance — joriy balans va oylik statistika\n"
            "/kurs — dollar kursi (Markaziy Bank)\n"
            "/help — ushbu yordam\n\n"
            "Tezkor qo'shish: <code>50000 taksi</code> yoki <code>100 usd</code> "
            "kabi yozib yuboring (avval tugmani tanlang).",
            reply_markup=MENU_KB,
        )
