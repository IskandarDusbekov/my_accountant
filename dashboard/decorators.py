from functools import wraps

from django.shortcuts import redirect


def admin_required(view_func):
    """Faqat administrator roli (yoki superuser) uchun."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return redirect('accounts:login')
        if not user.is_admin_role:
            return redirect('dashboard:index')
        return view_func(request, *args, **kwargs)

    return _wrapped
