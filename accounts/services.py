"""Tasdiqlangan foydalanuvchi uchun standart ma'lumotlarni yaratish."""

DEFAULT_INCOME_CATEGORIES = [
    'Ish haqi', 'Savdo', 'Freelance', 'Bonus', 'Boshqa',
]

DEFAULT_EXPENSE_CATEGORIES = [
    'Oziq-ovqat', 'Transport', 'Uy', 'Internet', 'Elektr', 'Gaz',
    'Telefon', 'Soliq', 'Dori', "O'qish", 'Sayohat', 'Boshqa',
]

DEFAULT_PAYMENT_TYPES = [
    'Naqd', 'Uzcard', 'Humo', 'Visa', 'MasterCard',
    'Click', 'Payme', "Bank o'tkazmasi",
]


def seed_defaults_for_user(user):
    """Kategoriya va to'lov turlarini bir marta yaratadi (idempotent)."""
    from finance.models import Category, PaymentType

    if Category.all_objects.filter(user=user).exists():
        return

    income_kind = Category.Kind.INCOME
    expense_kind = Category.Kind.EXPENSE

    Category.objects.bulk_create(
        [Category(user=user, name=n, kind=income_kind)
         for n in DEFAULT_INCOME_CATEGORIES]
        + [Category(user=user, name=n, kind=expense_kind)
           for n in DEFAULT_EXPENSE_CATEGORIES]
    )
    PaymentType.objects.bulk_create(
        [PaymentType(user=user, name=n) for n in DEFAULT_PAYMENT_TYPES]
    )
