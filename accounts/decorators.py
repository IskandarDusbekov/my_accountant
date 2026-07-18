from functools import wraps

from django.shortcuts import redirect


def approved_required(view_func):
    """Faqat tasdiqlangan (yoki superuser) foydalanuvchilar uchun."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return redirect('accounts:login')
        if not (user.is_approved or user.is_superuser):
            return redirect('accounts:pending')
        return view_func(request, *args, **kwargs)

    return _wrapped
