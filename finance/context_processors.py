"""Kurs ma'lumotini barcha shablonlarga uzatadi (tarmoqsiz, DB'dan)."""
from . import rates


def exchange_rate(request):
    usd = rates.latest('USD')
    return {'usd_rate': usd}
