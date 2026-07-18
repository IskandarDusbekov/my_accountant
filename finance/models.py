import uuid as uuid_lib
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Currency(models.TextChoices):
    UZS = 'UZS', "so'm"
    USD = 'USD', 'dollar'


# Valyuta belgilari (UI uchun)
CURRENCY_SYMBOL = {'UZS': "so'm", 'USD': '$'}


# ---------------------------------------------------------------------------
# Soft delete infrastruktura
# ---------------------------------------------------------------------------
class SoftDeleteQuerySet(models.QuerySet):
    def alive(self):
        return self.filter(deleted_at__isnull=True)

    def dead(self):
        return self.filter(deleted_at__isnull=False)


class SoftDeleteManager(models.Manager):
    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db).filter(
            deleted_at__isnull=True
        )


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def delete(self, using=None, keep_parents=False):
        """Soft delete — yozuvni o'chirmaydi, faqat belgilaydi."""
        self.deleted_at = timezone.now()
        self.save(update_fields=['deleted_at'])

    def hard_delete(self, using=None, keep_parents=False):
        super().delete(using=using, keep_parents=keep_parents)

    def restore(self):
        self.deleted_at = None
        self.save(update_fields=['deleted_at'])


# ---------------------------------------------------------------------------
# Kategoriya va to'lov turi
# ---------------------------------------------------------------------------
class Category(TimeStampedModel):
    class Kind(models.TextChoices):
        INCOME = 'income', 'Daromad'
        EXPENSE = 'expense', 'Xarajat'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='categories',
    )
    name = models.CharField(max_length=100, verbose_name='Nomi')
    kind = models.CharField(
        max_length=10, choices=Kind.choices, verbose_name='Turi'
    )
    icon = models.CharField(max_length=50, blank=True, verbose_name='Ikonka')

    class Meta:
        verbose_name = 'Kategoriya'
        verbose_name_plural = 'Kategoriyalar'
        ordering = ['name']

    def __str__(self):
        return self.name


class PaymentType(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='payment_types',
    )
    name = models.CharField(max_length=100, verbose_name='Nomi')

    class Meta:
        verbose_name = "To'lov turi"
        verbose_name_plural = "To'lov turlari"
        ordering = ['name']

    def __str__(self):
        return self.name


# ---------------------------------------------------------------------------
# Daromad va xarajat
# ---------------------------------------------------------------------------
class Transaction(TimeStampedModel):
    """Daromad va xarajat uchun umumiy abstrakt model."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE
    )
    amount = models.DecimalField(
        max_digits=15, decimal_places=2, verbose_name='Summa'
    )
    currency = models.CharField(
        max_length=3, choices=Currency.choices,
        default=Currency.UZS, verbose_name='Valyuta',
    )
    date = models.DateField(default=timezone.now, verbose_name='Sana')
    note = models.TextField(blank=True, verbose_name='Izoh')

    class Meta:
        abstract = True
        ordering = ['-date', '-created_at']


class Income(Transaction):
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='incomes', verbose_name='Kategoriya',
    )
    payment_type = models.ForeignKey(
        PaymentType, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='incomes', verbose_name="To'lov turi",
    )

    class Meta(Transaction.Meta):
        verbose_name = 'Daromad'
        verbose_name_plural = 'Daromadlar'

    def __str__(self):
        return f'+{self.amount} {self.currency}'


class Expense(Transaction):
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='expenses', verbose_name='Kategoriya',
    )
    payment_type = models.ForeignKey(
        PaymentType, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='expenses', verbose_name="To'lov turi",
    )

    class Meta(Transaction.Meta):
        verbose_name = 'Xarajat'
        verbose_name_plural = 'Xarajatlar'

    def __str__(self):
        return f'-{self.amount} {self.currency}'


# ---------------------------------------------------------------------------
# Qarzlar — "Qarz daftari" (kontakt + operatsiyalar)
# ---------------------------------------------------------------------------
class DebtContact(TimeStampedModel):
    """Bir odam bilan qarz-hisob kitobi. Har bir kontakt ostida ko'plab
    operatsiyalar (DebtEntry) bo'ladi, sof balans avtomatik hisoblanadi.
    """

    class LinkStatus(models.TextChoices):
        NONE = 'none', 'Ulanmagan'
        PENDING = 'pending', "So'rov yuborilgan"
        ACCEPTED = 'accepted', 'Ulangan'
        REJECTED = 'rejected', 'Rad etilgan'

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Faol'
        SETTLE_PENDING = 'settle_pending', 'Uzish kutilmoqda'
        SETTLED = 'settled', 'Uzilgan'

    # URL'da ketma-ket ID o'rniga taxmin qilib bo'lmaydigan identifikator
    uuid = models.UUIDField(
        default=uuid_lib.uuid4, unique=True, editable=False, db_index=True,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='debt_contacts', verbose_name='Egasi',
    )
    name = models.CharField(max_length=150, verbose_name='Ism')

    # Ro'yxatdan o'tgan foydalanuvchiga ulash (ixtiyoriy)
    linked_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='linked_debt_contacts',
        verbose_name='Ulangan foydalanuvchi',
    )
    link_status = models.CharField(
        max_length=10, choices=LinkStatus.choices,
        default=LinkStatus.NONE, verbose_name='Ulanish holati',
    )
    link_requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='+',
    )

    status = models.CharField(
        max_length=15, choices=Status.choices,
        default=Status.ACTIVE, verbose_name='Holati',
    )
    settle_requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='+',
    )

    class Meta:
        verbose_name = 'Qarz kontakti'
        verbose_name_plural = 'Qarz kontaktlari'
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def is_linked(self):
        return self.link_status == self.LinkStatus.ACCEPTED and self.linked_user_id

    def currency_totals(self):
        """Har valyuta bo'yicha alohida jami (egasi nuqtai nazaridan).
        {currency: {'gave', 'received', 'net'}}. Valyutalar ARALASHMAYDI.
        net > 0 — kontakt egasiga qarzdor; net < 0 — egasi kontaktga qarzdor.
        """
        from collections import defaultdict
        data = defaultdict(lambda: {'gave': Decimal('0'), 'received': Decimal('0')})
        for e in self.entries.all():
            if e.direction == DebtEntry.Direction.GAVE:
                data[e.currency]['gave'] += e.amount
            else:
                data[e.currency]['received'] += e.amount
        result = {}
        for cur, d in data.items():
            result[cur] = {
                'gave': d['gave'],
                'received': d['received'],
                'net': d['gave'] - d['received'],
            }
        return result

    def nets(self):
        """Har valyuta bo'yicha sof qoldiq: {currency: net} (0 dan farqlilar)."""
        return {
            cur: t['net']
            for cur, t in self.currency_totals().items()
            if t['net'] != 0
        }

    @property
    def is_empty(self):
        return not self.entries.exists()


class DebtEntry(TimeStampedModel):
    """Kontakt ostidagi bitta oldi-berdi operatsiyasi."""

    class Direction(models.TextChoices):
        GAVE = 'gave', 'Berdim'         # egasi kontaktga berdi
        RECEIVED = 'received', 'Oldim'  # egasi kontaktdan oldi

    contact = models.ForeignKey(
        DebtContact, on_delete=models.CASCADE, related_name='entries',
    )
    direction = models.CharField(
        max_length=10, choices=Direction.choices, verbose_name="Turi"
    )
    amount = models.DecimalField(
        max_digits=15, decimal_places=2, verbose_name='Summa'
    )
    currency = models.CharField(
        max_length=3, choices=Currency.choices,
        default=Currency.UZS, verbose_name='Valyuta',
    )
    date = models.DateField(default=timezone.now, verbose_name='Sana')
    note = models.TextField(blank=True, verbose_name='Izoh')
    image = models.ImageField(
        upload_to='debt_receipts/%Y/%m/', null=True, blank=True,
        verbose_name='Chek / rasm',
    )
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='+', verbose_name="Kim qo'shgan",
    )

    class Meta:
        verbose_name = 'Qarz operatsiyasi'
        verbose_name_plural = 'Qarz operatsiyalari'
        ordering = ['-date', '-created_at']

    def __str__(self):
        sign = '+' if self.direction == self.Direction.GAVE else '-'
        return f'{sign}{self.amount} {self.currency}'

    @property
    def signed_amount(self):
        if self.direction == self.Direction.GAVE:
            return self.amount
        return -self.amount


# ---------------------------------------------------------------------------
# Valyuta kursi (Markaziy Bank — cbu.uz)
# ---------------------------------------------------------------------------
class ExchangeRate(models.Model):
    """Markaziy Bank kursi. 1 birlik valyuta necha so'm ekanini saqlaydi."""

    code = models.CharField(max_length=3, verbose_name='Valyuta')
    rate = models.DecimalField(
        max_digits=15, decimal_places=2, verbose_name="Kurs (so'm)"
    )
    diff = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name="O'zgarish"
    )
    date = models.DateField(verbose_name='Kurs sanasi')
    fetched_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Valyuta kursi'
        verbose_name_plural = 'Valyuta kurslari'
        unique_together = ('code', 'date')
        ordering = ['-date']

    def __str__(self):
        return f'{self.code} = {self.rate} ({self.date})'


# ---------------------------------------------------------------------------
# Oylik budjet
# ---------------------------------------------------------------------------
class Budget(TimeStampedModel):
    """Kategoriya bo'yicha oylik xarajat limiti."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='budgets',
    )
    category = models.ForeignKey(
        Category, on_delete=models.CASCADE, related_name='budgets',
        verbose_name='Kategoriya',
    )
    amount = models.DecimalField(
        max_digits=15, decimal_places=2, verbose_name='Oylik limit'
    )
    currency = models.CharField(
        max_length=3, choices=Currency.choices,
        default=Currency.UZS, verbose_name='Valyuta',
    )

    class Meta:
        verbose_name = 'Budjet'
        verbose_name_plural = 'Budjetlar'
        unique_together = ('user', 'category', 'currency')
        ordering = ['category__name']

    def __str__(self):
        return f'{self.category} — {self.amount} {self.currency}'
