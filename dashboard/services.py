"""Dashboard va hisobotlar uchun statistik hisob-kitoblar.

MUHIM: valyutalar hech qachon aralashtirilmaydi — har bir valyuta (UZS, USD)
alohida hisoblanadi. Konvertatsiya yo'q.
"""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Case, DecimalField, F, Sum, When
from django.db.models.functions import TruncMonth

from finance.models import (
    CURRENCY_SYMBOL, Budget, Currency, DebtContact, DebtEntry, Expense, Income,
)

ZERO = Decimal('0')
CURRENCY_ORDER = ['UZS', 'USD']


def _sum_by_currency(qs):
    """{currency: total} — valyuta bo'yicha alohida yig'indi."""
    rows = qs.values('currency').annotate(total=Sum('amount'))
    return {r['currency']: (r['total'] or ZERO) for r in rows}


def debt_totals_by_currency(user):
    """Kontaktlar sof balansidan valyuta bo'yicha olinadigan/to'lanadigan.
    ({currency: receivable}, {currency: payable}). Uzilganlar chiqariladi.
    """
    rows = (
        DebtEntry.objects
        .filter(contact__user=user, contact__deleted_at__isnull=True)
        .exclude(contact__status=DebtContact.Status.SETTLED)
        .values('contact', 'currency')
        .annotate(net=Sum(Case(
            When(direction=DebtEntry.Direction.GAVE, then=F('amount')),
            default=-F('amount'), output_field=DecimalField(),
        )))
    )
    receivable = defaultdict(lambda: ZERO)
    payable = defaultdict(lambda: ZERO)
    for r in rows:
        net = r['net'] or ZERO
        cur = r['currency']
        if net > 0:
            receivable[cur] += net
        elif net < 0:
            payable[cur] += -net
    return dict(receivable), dict(payable)


def _ordered(codes):
    codes = set(codes) | {Currency.UZS}
    known = [c for c in CURRENCY_ORDER if c in codes]
    extra = sorted(c for c in codes if c not in CURRENCY_ORDER)
    return known + extra


def dashboard_stats(user):
    """Har valyuta uchun alohida statistika ro'yxatini qaytaradi."""
    today = date.today()
    month_start = today.replace(day=1)

    incomes = Income.objects.filter(user=user)
    expenses = Expense.objects.filter(user=user)

    total_inc = _sum_by_currency(incomes)
    total_exp = _sum_by_currency(expenses)
    today_inc = _sum_by_currency(incomes.filter(date=today))
    today_exp = _sum_by_currency(expenses.filter(date=today))
    month_inc = _sum_by_currency(incomes.filter(date__gte=month_start))
    month_exp = _sum_by_currency(expenses.filter(date__gte=month_start))
    receivable, payable = debt_totals_by_currency(user)

    codes = _ordered(
        set(total_inc) | set(total_exp) | set(receivable) | set(payable)
    )

    per_currency = []
    for c in codes:
        ti, te = total_inc.get(c, ZERO), total_exp.get(c, ZERO)
        mi, me = month_inc.get(c, ZERO), month_exp.get(c, ZERO)
        per_currency.append({
            'code': c,
            'symbol': CURRENCY_SYMBOL.get(c, c),
            'balance': ti - te,
            'today_income': today_inc.get(c, ZERO),
            'today_expense': today_exp.get(c, ZERO),
            'month_income': mi,
            'month_expense': me,
            'month_profit': mi - me,
            'receivable': receivable.get(c, ZERO),
            'payable': payable.get(c, ZERO),
        })

    # Taxminiy umumiy balans (so'mda) — valyutalar CBU kursi bo'yicha jamlanadi.
    # Bu faqat KO'RSATISH uchun; asl hisoblar alohida qoladi.
    from finance import rates
    approx_uzs = None
    if any(c != 'UZS' for c in codes):
        total = ZERO
        ok = True
        for cur in per_currency:
            converted = rates.to_uzs(cur['balance'], cur['code'])
            if converted is None:
                ok = False
                break
            total += converted
        approx_uzs = total if ok else None

    return {
        'per_currency': per_currency,
        'currencies': codes,
        'approx_uzs': approx_uzs,
    }


def admin_stats():
    """Administrator paneli uchun umumiy (barcha foydalanuvchilar) statistikasi."""
    from accounts.models import LoginHistory, User

    users = User.objects.all()
    total_users = users.count()
    approved = users.filter(status=User.Status.APPROVED).count()
    pending = users.filter(status=User.Status.PENDING).count()
    verified = users.filter(phone_verified=True).count()
    telegram_linked = users.exclude(telegram_chat_id='').count()

    # Barcha foydalanuvchilar bo'yicha moliya (valyuta alohida)
    total_income = _sum_by_currency(Income.objects.all())
    total_expense = _sum_by_currency(Expense.objects.all())
    finance_codes = _ordered(set(total_income) | set(total_expense))
    finance = [
        {'code': c, 'symbol': CURRENCY_SYMBOL.get(c, c),
         'income': total_income.get(c, ZERO), 'expense': total_expense.get(c, ZERO)}
        for c in finance_codes
    ]

    counts = {
        'income': Income.objects.count(),
        'expense': Expense.objects.count(),
        'contacts': DebtContact.objects.count(),
        'entries': DebtEntry.objects.count(),
    }

    # Foydalanuvchilar o'sishi (oxirgi 6 oy, ro'yxatdan o'tish sanasi bo'yicha)
    today = date.today()
    start = (today.replace(day=1) - timedelta(days=30 * 5)).replace(day=1)
    reg_rows = (
        users.filter(date_joined__date__gte=start)
        .annotate(m=TruncMonth('date_joined'))
        .values('m').annotate(c=Sum(Case(When(pk__gt=0, then=1),
                                         output_field=DecimalField())))
    )
    reg_map = {r['m'].strftime('%Y-%m'): int(r['c'] or 0) for r in reg_rows}
    labels, data = [], []
    cursor = start
    for _ in range(6):
        labels.append(cursor.strftime('%b %Y'))
        data.append(reg_map.get(cursor.strftime('%Y-%m'), 0))
        cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)

    recent_users = list(users.order_by('-date_joined')[:8])
    recent_logins = list(
        LoginHistory.objects.select_related('user').order_by('-created_at')[:8]
    )

    return {
        'total_users': total_users, 'approved': approved, 'pending': pending,
        'verified': verified, 'telegram_linked': telegram_linked,
        'finance': finance, 'counts': counts,
        'growth': {'labels': labels, 'data': data},
        'recent_users': recent_users, 'recent_logins': recent_logins,
    }


def user_finance_summary(user):
    """Bitta foydalanuvchining valyuta bo'yicha moliyaviy xulosasi (admin uchun)."""
    inc = _sum_by_currency(Income.objects.filter(user=user))
    exp = _sum_by_currency(Expense.objects.filter(user=user))
    receivable, payable = debt_totals_by_currency(user)
    codes = _ordered(set(inc) | set(exp) | set(receivable) | set(payable))
    return [
        {
            'code': c, 'symbol': CURRENCY_SYMBOL.get(c, c),
            'income': inc.get(c, ZERO), 'expense': exp.get(c, ZERO),
            'balance': inc.get(c, ZERO) - exp.get(c, ZERO),
            'receivable': receivable.get(c, ZERO), 'payable': payable.get(c, ZERO),
        }
        for c in codes
    ]


def budget_progress(user):
    """Joriy oy uchun har bir budjet bo'yicha sarflangan summa va foiz."""
    month_start = date.today().replace(day=1)
    budgets = Budget.objects.filter(user=user).select_related('category')
    result = []
    for b in budgets:
        spent = Expense.objects.filter(
            user=user, category=b.category, currency=b.currency,
            date__gte=month_start,
        ).aggregate(s=Sum('amount'))['s'] or ZERO
        limit = b.amount or ZERO
        pct = float(spent) / float(limit) * 100 if limit else 0
        result.append({
            'budget': b,
            'spent': spent,
            'remaining': limit - spent,
            'pct': round(pct, 1),
            'pct_bar': min(pct, 100),
            'over': spent > limit,
            'symbol': CURRENCY_SYMBOL.get(b.currency, b.currency),
        })
    return result


def recent_transactions(user, limit=8):
    """Oxirgi daromad va xarajatlarni birlashtirib qaytaradi."""
    incomes = [
        {'type': 'income', 'amount': i.amount, 'currency': i.currency,
         'category': i.category, 'date': i.date, 'note': i.note}
        for i in Income.objects.filter(user=user).select_related('category')[:limit]
    ]
    expenses = [
        {'type': 'expense', 'amount': e.amount, 'currency': e.currency,
         'category': e.category, 'date': e.date, 'note': e.note}
        for e in Expense.objects.filter(user=user).select_related('category')[:limit]
    ]
    combined = sorted(incomes + expenses, key=lambda x: x['date'], reverse=True)
    return combined[:limit]


def monthly_series(user, months=6, currency=Currency.UZS):
    """Oxirgi N oy uchun daromad/xarajat qatorlari (bitta valyuta bo'yicha)."""
    today = date.today()
    start = (today.replace(day=1) - timedelta(days=30 * (months - 1))).replace(day=1)

    def by_month(model):
        rows = (
            model.objects.filter(user=user, date__gte=start, currency=currency)
            .annotate(m=TruncMonth('date'))
            .values('m')
            .annotate(total=Sum('amount'))
        )
        return {r['m'].strftime('%Y-%m'): float(r['total'] or 0) for r in rows}

    inc = by_month(Income)
    exp = by_month(Expense)

    labels, income_data, expense_data = [], [], []
    cursor = start
    for _ in range(months):
        key = cursor.strftime('%Y-%m')
        labels.append(cursor.strftime('%b %Y'))
        income_data.append(inc.get(key, 0))
        expense_data.append(exp.get(key, 0))
        if cursor.month == 12:
            cursor = cursor.replace(year=cursor.year + 1, month=1)
        else:
            cursor = cursor.replace(month=cursor.month + 1)

    return {'labels': labels, 'income': income_data, 'expense': expense_data,
            'currency': currency}


def expense_by_category(user, currency=Currency.UZS):
    """Xarajatlarni kategoriya bo'yicha guruhlaydi (bitta valyuta bo'yicha)."""
    rows = (
        Expense.objects.filter(user=user, currency=currency)
        .values('category__name')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )
    labels = [r['category__name'] or 'Boshqa' for r in rows]
    data = [float(r['total'] or 0) for r in rows]
    return {'labels': labels, 'data': data}
