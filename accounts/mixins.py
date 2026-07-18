from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


class ApprovedUserMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Faqat administrator tasdiqlagan foydalanuvchilar kira oladi."""

    def test_func(self):
        user = self.request.user
        return user.is_authenticated and (user.is_approved or user.is_superuser)

    def handle_no_permission(self):
        from django.shortcuts import redirect
        if self.request.user.is_authenticated:
            return redirect('accounts:pending')
        return super().handle_no_permission()


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Faqat administrator roli (yoki superuser) uchun."""

    def test_func(self):
        user = self.request.user
        return user.is_authenticated and user.is_admin_role

    def handle_no_permission(self):
        from django.shortcuts import redirect
        if self.request.user.is_authenticated:
            return redirect('dashboard:index')
        return super().handle_no_permission()
