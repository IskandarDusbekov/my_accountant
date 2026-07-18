import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, View

from notifications import services as notify

from . import otp, security
from .forms import (
    LoginForm, OTPForm, PhoneResetRequestForm, PhoneSetPasswordForm, RegisterForm,
)
from .models import LoginHistory, OTPCode, User
from .services import seed_defaults_for_user

SESSION_OTP_USER = 'otp_user_id'
SESSION_RESET_USER = 'reset_user_id'
OTP_PURPOSE = OTPCode.Purpose.PHONE_VERIFY
RESET_PURPOSE = OTPCode.Purpose.PASSWORD_RESET


def _client_ip(request):
    return security.client_ip(request)


def _bot_deep_link():
    from django.conf import settings
    bot = settings.TELEGRAM_BOT_USERNAME
    return f'https://t.me/{bot}?start=reg' if bot else ''


class RegisterView(CreateView):
    form_class = RegisterForm
    template_name = 'accounts/register.html'
    success_url = reverse_lazy('accounts:otp_verify')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('dashboard:index')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        # Hali OTP yuborilmaydi — bot telefon ulangach yuboradi
        self.request.session[SESSION_OTP_USER] = self.object.pk
        return response


class PhoneVerifyView(View):
    """Telefonni Telegram bot orqali tasdiqlash + OTP kiritish sahifasi."""
    template_name = 'accounts/otp_verify.html'

    def _get_user(self, request):
        user_id = request.session.get(SESSION_OTP_USER)
        if not user_id:
            return None
        return User.objects.filter(pk=user_id, phone_verified=False).first()

    def _ctx(self, user, form):
        from .utils import phone_display
        return {
            'form': form, 'phone': phone_display(user.phone),
            'deep_link': _bot_deep_link(),
        }

    def get(self, request):
        user = self._get_user(request)
        if user is None:
            return redirect('accounts:register')
        return render(request, self.template_name, self._ctx(user, OTPForm()))

    def post(self, request):
        user = self._get_user(request)
        if user is None:
            return redirect('accounts:register')
        form = OTPForm(request.POST)
        if form.is_valid():
            ok, reason = otp.verify_otp(user, form.cleaned_data['code'], OTP_PURPOSE)
            if ok:
                user.phone_verified = True
                user.status = User.Status.APPROVED
                user.save(update_fields=['phone_verified', 'status'])
                seed_defaults_for_user(user)
                request.session.pop(SESSION_OTP_USER, None)
                auth_login(request, user)
                messages.success(request, "Tasdiqlandi! Xush kelibsiz.")
                return redirect('dashboard:index')
            reasons = {
                'none': "Kod topilmadi yoki muddati o'tgan. Botda raqamni qayta ulang.",
                'wrong': "Kod noto'g'ri.",
                'too_many': "Urinishlar tugadi. Botda raqamni qayta ulang.",
            }
            messages.error(request, reasons.get(reason, "Kod xato."))
        return render(request, self.template_name, self._ctx(user, form))


# ---------------------------------------------------------------------------
# Parol tiklash — Telegram orqali OTP
# ---------------------------------------------------------------------------
class PasswordResetRequestView(View):
    template_name = 'accounts/password_reset.html'

    def get(self, request):
        return render(request, self.template_name, {'form': PhoneResetRequestForm()})

    def post(self, request):
        form = PhoneResetRequestForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data['phone']
            user = User.objects.filter(
                phone=phone, phone_verified=True,
            ).exclude(telegram_chat_id='').first()
            # Xavfsizlik: mavjud/mavjud emasligini oshkor qilmaymiz
            if user is not None:
                code = otp.create_otp(user, RESET_PURPOSE)
                notify.send_otp_telegram(user, code, 'Parolni tiklash')
                request.session[SESSION_RESET_USER] = user.pk
            messages.info(
                request,
                "Agar bu raqam ro'yxatda bo'lsa, Telegramga tasdiqlash kodi yuborildi.",
            )
            return redirect('accounts:password_reset_confirm')
        return render(request, self.template_name, {'form': form})


class PasswordResetConfirmView(View):
    template_name = 'accounts/password_reset_confirm.html'

    def _get_user(self, request):
        uid = request.session.get(SESSION_RESET_USER)
        return User.objects.filter(pk=uid).first() if uid else None

    def get(self, request):
        if self._get_user(request) is None:
            return redirect('accounts:password_reset')
        return render(request, self.template_name, {'form': PhoneSetPasswordForm()})

    def post(self, request):
        user = self._get_user(request)
        if user is None:
            return redirect('accounts:password_reset')
        form = PhoneSetPasswordForm(request.POST)
        if form.is_valid():
            ok, reason = otp.verify_otp(user, form.cleaned_data['code'], RESET_PURPOSE)
            if not ok:
                reasons = {
                    'none': "Kod muddati o'tgan.", 'wrong': "Kod noto'g'ri.",
                    'too_many': "Urinishlar tugadi. Qaytadan boshlang.",
                }
                messages.error(request, reasons.get(reason, "Kod xato."))
            else:
                user.set_password(form.cleaned_data['new_password1'])
                user.save(update_fields=['password'])
                request.session.pop(SESSION_RESET_USER, None)
                messages.success(request, "Parol yangilandi! Endi kiring.")
                return redirect('accounts:login')
        return render(request, self.template_name, {'form': form})


class AppLoginView(LoginView):
    form_class = LoginForm
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        # Bloklangan bo'lsa — urinishga ruxsat yo'q
        ip = security.client_ip(request)
        username = request.POST.get('username', '')
        if security.is_locked(username, ip):
            mins = settings.LOGIN_LOCKOUT_SECONDS // 60
            messages.error(
                request,
                f"Juda ko'p urinish. Iltimos, {mins} daqiqadan so'ng qayta urining.",
            )
            return redirect('accounts:login')
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        # Noto'g'ri parol — urinishni sanaymiz
        ip = security.client_ip(self.request)
        username = self.request.POST.get('username', '')
        count = security.record_failure(username, ip)
        left = max(settings.LOGIN_MAX_ATTEMPTS - count, 0)
        if left:
            messages.warning(self.request, f"Login yoki parol xato. Qolgan urinish: {left}.")
        else:
            mins = settings.LOGIN_LOCKOUT_SECONDS // 60
            messages.error(self.request, f"Urinishlar tugadi. {mins} daqiqaga bloklandi.")
        return super().form_invalid(form)

    def form_valid(self, form):
        user = form.get_user()
        ip = security.client_ip(self.request)
        security.reset(self.request.POST.get('username', ''), ip)
        # Rad etilgan hisob — kirishga ruxsat yo'q
        if user.status == User.Status.REJECTED and not user.is_superuser:
            messages.error(self.request, 'Hisobingiz bloklangan.')
            return redirect('accounts:login')
        # Telefon tasdiqlanmagan bo'lsa — tasdiqlash sahifasiga
        if not user.is_verified:
            self.request.session[SESSION_OTP_USER] = user.pk
            messages.warning(self.request, "Avval telefoningizni tasdiqlang.")
            return redirect('accounts:otp_verify')
        response = super().form_valid(form)
        LoginHistory.objects.create(
            user=user, ip_address=ip,
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
        )
        notify.notify_new_login(user, ip)
        return response


class PendingView(TemplateView):
    template_name = 'accounts/pending.html'


def logout_view(request):
    logout(request)
    messages.info(request, 'Tizimdan chiqdingiz.')
    return redirect('accounts:login')


# ---------------------------------------------------------------------------
# Telegram ulanish (6-bosqich)
# ---------------------------------------------------------------------------
@login_required(login_url='accounts:login')
def telegram_connect(request):
    """Foydalanuvchini botga ulash uchun havola beradi."""
    from django.conf import settings

    user = request.user
    if not user.telegram_link_token:
        user.telegram_link_token = secrets.token_urlsafe(16)
        user.save(update_fields=['telegram_link_token'])

    bot_username = settings.TELEGRAM_BOT_USERNAME
    deep_link = (
        f'https://t.me/{bot_username}?start={user.telegram_link_token}'
        if bot_username else ''
    )
    return render(request, 'accounts/telegram_connect.html', {
        'deep_link': deep_link,
        'bot_username': bot_username,
        'connected': user.telegram_connected,
    })


@login_required(login_url='accounts:login')
def telegram_disconnect(request):
    user = request.user
    user.telegram_chat_id = ''
    user.telegram_link_token = ''
    user.save(update_fields=['telegram_chat_id', 'telegram_link_token'])
    messages.info(request, 'Telegram uzildi.')
    return redirect('accounts:telegram_connect')
