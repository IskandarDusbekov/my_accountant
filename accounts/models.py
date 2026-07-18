from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Maxsus foydalanuvchi modeli.

    Ro'yxatdan o'tgan foydalanuvchi PENDING holatida bo'ladi va
    administrator tasdiqlaguncha tizimga kira olmaydi.
    """

    class Status(models.TextChoices):
        PENDING = 'pending', 'Kutilmoqda'
        APPROVED = 'approved', 'Tasdiqlangan'
        REJECTED = 'rejected', 'Rad etilgan'

    class Role(models.TextChoices):
        ADMIN = 'admin', 'Administrator'
        USER = 'user', 'Foydalanuvchi'

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name='Holati',
    )
    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.USER,
        verbose_name='Rol',
    )
    phone = models.CharField(max_length=20, blank=True, verbose_name='Telefon')

    # Tasdiqlash (OTP) — email eskirdi, endi telefon/Telegram orqali
    email_verified = models.BooleanField(
        default=False, verbose_name='Email tasdiqlangan'
    )
    phone_verified = models.BooleanField(
        default=False, verbose_name='Telefon tasdiqlangan'
    )

    # Telegram ulanishi
    telegram_chat_id = models.CharField(
        max_length=32, blank=True, verbose_name='Telegram chat ID'
    )
    telegram_link_token = models.CharField(
        max_length=40, blank=True, verbose_name='Telegram ulanish tokeni'
    )

    class Meta:
        verbose_name = 'Foydalanuvchi'
        verbose_name_plural = 'Foydalanuvchilar'
        constraints = [
            models.UniqueConstraint(
                fields=['phone'],
                condition=~models.Q(phone=''),
                name='unique_nonblank_phone',
            ),
        ]

    @property
    def is_verified(self):
        return self.phone_verified or self.email_verified or self.is_superuser

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def is_approved(self):
        return self.status == self.Status.APPROVED

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def telegram_connected(self):
        return bool(self.telegram_chat_id)


class LoginHistory(models.Model):
    """Xavfsizlik uchun login tarixi (IP loglari)."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='login_history'
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Login tarixi'
        verbose_name_plural = 'Login tarixi'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} — {self.created_at:%Y-%m-%d %H:%M}'


class OTPCode(models.Model):
    """Email tasdiqlash uchun bir martalik kod (5-bosqich)."""

    class Purpose(models.TextChoices):
        EMAIL_VERIFY = 'email_verify', 'Email tasdiqlash'
        PHONE_VERIFY = 'phone_verify', 'Telefon tasdiqlash'
        PASSWORD_RESET = 'password_reset', 'Parol tiklash'

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='otp_codes'
    )
    code = models.CharField(max_length=6)
    purpose = models.CharField(
        max_length=20, choices=Purpose.choices,
        default=Purpose.EMAIL_VERIFY,
    )
    is_used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        verbose_name = 'OTP kod'
        verbose_name_plural = 'OTP kodlar'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} — {self.code} ({self.purpose})'

    @property
    def is_expired(self):
        from django.utils import timezone
        return timezone.now() > self.expires_at

    @property
    def is_valid(self):
        return not self.is_used and not self.is_expired
