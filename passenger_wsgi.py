"""Phusion Passenger kirish nuqtasi (cPanel / shared hosting).

cPanel'da "Setup Python App" orqali ilova yaratilganda Passenger o'zi
to'g'ri Python interpretatorini (virtualenv) ishlatadi va bu fayldagi
`application` obyektini chaqiradi.

Agar hosting virtualenv'ni avtomatik ulamasa, quyidagi INTERP blokini
oching va yo'lni o'zingiznikiga moslang.
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

# --- Agar kerak bo'lsa: virtualenv Python'iga o'tish ---
# INTERP = str(BASE_DIR / 'venv' / 'bin' / 'python')
# if sys.executable != INTERP:
#     os.execl(INTERP, INTERP, *sys.argv)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.settings')

from src.wsgi import application  # noqa: E402  (Passenger shu obyektni qidiradi)
