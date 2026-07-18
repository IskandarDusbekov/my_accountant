from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
    UserCreationForm,
)

from .models import User


INPUT_CLS = 'field-input'


def _style(fields):
    for field in fields.values():
        field.widget.attrs['class'] = INPUT_CLS


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=150, label='Ism')
    phone = forms.CharField(
        max_length=20, label='Telefon',
        widget=forms.TextInput(attrs={'placeholder': '+998 90 123 45 67'}),
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'phone', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)

    def clean_phone(self):
        from .utils import normalize_phone
        phone = normalize_phone(self.cleaned_data['phone'])
        if not phone:
            raise forms.ValidationError("Telefon raqam noto'g'ri. Masalan: +998901234567")
        if User.objects.filter(phone=phone, phone_verified=True).exists():
            raise forms.ValidationError('Bu raqam allaqachon ro\'yxatdan o\'tgan.')
        return phone

    def save(self, commit=True):
        user = super().save(commit=False)
        user.phone = self.cleaned_data['phone']
        user.status = User.Status.PENDING
        user.role = User.Role.USER
        user.phone_verified = False
        if commit:
            user.save()
        return user


class PhoneResetRequestForm(forms.Form):
    phone = forms.CharField(
        max_length=20, label='Telefon',
        widget=forms.TextInput(attrs={
            'class': INPUT_CLS, 'placeholder': '+998 90 123 45 67',
        }),
    )

    def clean_phone(self):
        from .utils import normalize_phone
        phone = normalize_phone(self.cleaned_data['phone'])
        if not phone:
            raise forms.ValidationError("Telefon raqam noto'g'ri.")
        return phone


class PhoneSetPasswordForm(forms.Form):
    code = forms.CharField(
        max_length=6, min_length=6, label='Tasdiqlash kodi',
        widget=forms.TextInput(attrs={
            'inputmode': 'numeric', 'autocomplete': 'one-time-code',
            'class': INPUT_CLS + ' text-center tracking-[0.4em]',
        }),
    )
    new_password1 = forms.CharField(
        label='Yangi parol', widget=forms.PasswordInput(attrs={'class': INPUT_CLS}),
    )
    new_password2 = forms.CharField(
        label='Yangi parolni takrorlang',
        widget=forms.PasswordInput(attrs={'class': INPUT_CLS}),
    )

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get('new_password1'), cleaned.get('new_password2')
        if p1 and p2 and p1 != p2:
            self.add_error('new_password2', 'Parollar mos kelmadi.')
        return cleaned


class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)


class OTPForm(forms.Form):
    code = forms.CharField(
        label='Tasdiqlash kodi', max_length=6, min_length=6,
        widget=forms.TextInput(attrs={
            'inputmode': 'numeric', 'autocomplete': 'one-time-code',
            'placeholder': '______',
            'class': INPUT_CLS + ' text-center tracking-[0.5em] text-lg font-semibold',
        }),
    )

    def clean_code(self):
        code = self.cleaned_data['code'].strip()
        if not code.isdigit():
            raise forms.ValidationError('Kod faqat raqamlardan iborat bo\'lishi kerak.')
        return code


class StyledPasswordResetForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)


class StyledSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)
