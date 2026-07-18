"""Ochiq qarz balanslari bo'yicha Telegram eslatmalari yuboradi.

Ishlatish (masalan har kuni cron/scheduled task orqali):
    python manage.py send_debt_reminders
"""
from django.core.management.base import BaseCommand

from accounts.models import User
from finance.models import DebtContact


def _fmt(amount):
    return f'{amount:,.0f}'.replace(',', ' ')


class Command(BaseCommand):
    help = "Ochiq qarz balanslari bo'yicha Telegram eslatmalari yuboradi"

    def handle(self, *args, **options):
        from notifications import telegram

        users = User.objects.exclude(telegram_chat_id='')
        sent = 0
        for user in users:
            lines = []
            contacts = (
                DebtContact.objects
                .filter(user=user)
                .exclude(status=DebtContact.Status.SETTLED)
                .prefetch_related('entries')
            )
            for c in contacts:
                for cur, net in c.nets().items():
                    if net > 0:
                        lines.append(f"🟢 <b>{c.name}</b> sizga {_fmt(net)} {cur} qarzdor")
                    elif net < 0:
                        lines.append(f"🔴 <b>{c.name}</b>ga {_fmt(-net)} {cur} qarzingiz bor")
            if not lines:
                continue
            telegram.send_message(
                user.telegram_chat_id,
                "📋 <b>Qarz eslatmasi</b>\n\n" + "\n".join(lines),
            )
            sent += 1
        self.stdout.write(self.style.SUCCESS(f'{sent} foydalanuvchiga eslatma yuborildi.'))
