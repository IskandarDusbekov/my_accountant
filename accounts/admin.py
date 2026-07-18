from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from notifications import services as notify

from .models import LoginHistory, OTPCode, User
from .services import seed_defaults_for_user


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        'username', 'get_full_name', 'phone', 'status', 'role',
        'phone_verified', 'telegram_connected',
    )
    list_filter = ('status', 'role', 'phone_verified', 'is_staff', 'is_superuser')
    actions = ('approve_users', 'reject_users')

    fieldsets = UserAdmin.fieldsets + (
        ('Hisob holati', {'fields': (
            'status', 'role', 'phone', 'phone_verified', 'email_verified',
            'telegram_chat_id', 'telegram_link_token',
        )}),
    )

    @admin.action(description='Tanlangan foydalanuvchilarni tasdiqlash')
    def approve_users(self, request, queryset):
        count = 0
        for user in queryset:
            if user.status != User.Status.APPROVED:
                user.status = User.Status.APPROVED
                user.save(update_fields=['status'])
                seed_defaults_for_user(user)
                notify.send_approval_email(user)
                count += 1
        self.message_user(request, f'{count} foydalanuvchi tasdiqlandi.')

    @admin.action(description='Tanlangan foydalanuvchilarni rad etish')
    def reject_users(self, request, queryset):
        updated = queryset.update(status=User.Status.REJECTED)
        self.message_user(request, f'{updated} foydalanuvchi rad etildi.')


@admin.register(OTPCode)
class OTPCodeAdmin(admin.ModelAdmin):
    list_display = ('user', 'code', 'purpose', 'is_used', 'created_at', 'expires_at')
    list_filter = ('purpose', 'is_used')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('created_at',)


@admin.register(LoginHistory)
class LoginHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'ip_address', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user__username', 'ip_address')
    readonly_fields = ('user', 'ip_address', 'user_agent', 'created_at')
