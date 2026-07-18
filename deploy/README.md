# MyHisobchi — serverga qo'yish (deploy)

Ikki variant: **A) cPanel / shared hosting (Passenger)** yoki **B) VPS (systemd)**.

---

## A) cPanel / shared hosting (Passenger)

### 1. Fayllarni yuklash
Loyihani serverga yuklang (masalan `~/myhisobchi/`). `venv/`, `db.sqlite3`,
`.env`, `media/`, `staticfiles/` ni yuklamang — ular serverda hosil bo'ladi.

### 2. Python App yaratish (cPanel → "Setup Python App")
- Python versiyasi: 3.11+
- Application root: `myhisobchi`
- Application startup file: `passenger_wsgi.py`
- Application Entry point: `application`
- Yaratilgach cPanel virtualenv beradi.

### 3. Paketlar va sozlash (SSH yoki cPanel terminal)
```bash
cd ~/myhisobchi
source /home/USER/virtualenv/myhisobchi/3.11/bin/activate   # cPanel bergan yo'l
pip install -r requirements.txt
cp .env.example .env        # va .env ni to'ldiring (pastga qarang)
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
```

### 4. `.env` (majburiy qiymatlar)
```
DEBUG=False
SECRET_KEY=<python -c "from django.core.management.utils import get_random_secret_key as g;print(g())">
ALLOWED_HOSTS=myhisobchi.uz,www.myhisobchi.uz
CSRF_TRUSTED_ORIGINS=https://myhisobchi.uz,https://www.myhisobchi.uz
SITE_URL=https://myhisobchi.uz
TELEGRAM_BOT_TOKEN=...
TELEGRAM_BOT_USERNAME=...
```

### 5. Qayta ishga tushirish
cPanel → Python App → **Restart**. (Yoki `touch tmp/restart.txt`.)

### 6. HTTPS
cPanel'da AutoSSL / Let's Encrypt ni yoqing — domenga SSL o'rnatiladi.
`DEBUG=False` bo'lsa Django avtomatik HTTPS'ga yo'naltiradi (barcha trafik shifrlanadi).

### 7. Telegram bot (long-polling)
Passenger faqat veb-ilovani yuritadi; bot **alohida jarayon**. Shared hostingda:
- SSH bo'lsa: `screen`/`tmux` da `python manage.py telegram_bot` ishlating, yoki
- Cron orqali tirik ushlab turing, yoki
- (tavsiya, keyinroq) webhook'ga o'tkazish mumkin.

### 8. Kurs va eslatmalar (cron)
cPanel → Cron Jobs:
```
0 10,16 * * *  cd ~/myhisobchi && venv/bin/python manage.py refresh_rates
0 9 * * *      cd ~/myhisobchi && venv/bin/python manage.py send_debt_reminders
```

---

## B) VPS (systemd)

Gunicorn + nginx + HTTPS (certbot). Bot va cron uchun quyidagi unit fayllar:

- `myaccountant-bot.service` — Telegram bot (doimiy)
- `myaccountant-reminders.{service,timer}` — kunlik eslatma
- `myaccountant-rates.{service,timer}` — kunlik kurs yangilash

```bash
sudo cp deploy/*.service deploy/*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now myaccountant-bot myaccountant-reminders.timer myaccountant-rates.timer
```

Veb: gunicorn `src.wsgi:application` + nginx reverse-proxy (443, Let's Encrypt).
`SECURE_PROXY_SSL_HEADER` sozlangan — nginx `X-Forwarded-Proto https` uzatsin.

---

## Muhim xavfsizlik eslatmalari
- **`.env` ni git'ga qo'shmang** (allaqachon `.gitignore`da).
- `DEBUG=False` — prod'da majburiy (HTTPS, xavfsiz cookie, HSTS yoqiladi).
- `SECRET_KEY` ni almashtiring.
- Faqat **bitta** `telegram_bot` jarayoni ishlasin (Telegram cheklovi).
- Ma'lumotlar bazasi (`db.sqlite3`) va `media/` ni muntazam zaxiralang.
