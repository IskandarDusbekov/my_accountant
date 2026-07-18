"""Markaziy Bank kurslarini yangilaydi (cron / systemd timer uchun).

    python manage.py refresh_rates
"""
from django.core.management.base import BaseCommand

from finance import rates


class Command(BaseCommand):
    help = "cbu.uz'dan valyuta kurslarini yangilaydi"

    def handle(self, *args, **options):
        for code in ('USD',):
            obj = rates.refresh(code)
            if obj:
                self.stdout.write(self.style.SUCCESS(
                    f'{code}: {obj.rate} so\'m ({obj.date})'
                ))
            else:
                self.stderr.write(self.style.WARNING(
                    f'{code}: yangilab bo\'lmadi (tarmoq yoki API xatosi)'
                ))
