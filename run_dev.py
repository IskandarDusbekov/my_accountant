#!/usr/bin/env python
"""Dev server ishga tushirgich.

Harness tayinlagan PORT muhit o'zgaruvchisidan foydalanadi (autoPort).
PORT bo'lmasa 8000 ga tushadi.
"""
import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.settings')
port = os.environ.get('PORT', '8000')
sys.argv = ['manage.py', 'runserver', f'127.0.0.1:{port}']

from django.core.management import execute_from_command_line

execute_from_command_line(sys.argv)
