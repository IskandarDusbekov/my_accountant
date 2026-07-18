from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.AppLoginView.as_view(), name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.RegisterView.as_view(), name='register'),
    path('pending/', views.PendingView.as_view(), name='pending'),

    # Telefon tasdiqlash (Telegram bot orqali OTP)
    path('verify/', views.PhoneVerifyView.as_view(), name='otp_verify'),

    # Telegram ulash
    path('telegram/', views.telegram_connect, name='telegram_connect'),
    path('telegram/disconnect/', views.telegram_disconnect, name='telegram_disconnect'),

    # Parolni tiklash — Telegram orqali OTP
    path('password-reset/', views.PasswordResetRequestView.as_view(), name='password_reset'),
    path('password-reset/confirm/', views.PasswordResetConfirmView.as_view(), name='password_reset_confirm'),
]
