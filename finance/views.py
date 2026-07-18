from django.contrib import messages
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.mixins import ApprovedUserMixin

from .forms import (
    BudgetForm, CategoryForm, ExpenseForm, IncomeForm, PaymentTypeForm,
)
from .models import Budget, Category, Expense, Income, PaymentType


class OwnerMixin(ApprovedUserMixin):
    """Foydalanuvchi faqat o'z yozuvlarini ko'radi/boshqaradi."""

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)


class OwnerFormMixin(OwnerMixin):
    """Form'ga joriy foydalanuvchini uzatadi."""

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs


# ---------------------------------------------------------------------------
# Daromadlar
# ---------------------------------------------------------------------------
class IncomeListView(OwnerMixin, ListView):
    model = Income
    template_name = 'finance/income_list.html'
    context_object_name = 'items'
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related('category', 'payment_type')
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(note__icontains=q) | Q(category__name__icontains=q)
            )
        return qs


class IncomeCreateView(OwnerFormMixin, CreateView):
    model = Income
    form_class = IncomeForm
    template_name = 'finance/transaction_form.html'
    success_url = reverse_lazy('finance:income_list')
    extra_context = {'title': "Daromad qo'shish", 'kind': 'income'}

    def form_valid(self, form):
        messages.success(self.request, "Daromad qo'shildi.")
        return super().form_valid(form)


class IncomeUpdateView(OwnerFormMixin, UpdateView):
    model = Income
    form_class = IncomeForm
    template_name = 'finance/transaction_form.html'
    success_url = reverse_lazy('finance:income_list')
    extra_context = {'title': 'Daromadni tahrirlash', 'kind': 'income'}


class IncomeDeleteView(OwnerMixin, DeleteView):
    model = Income
    template_name = 'finance/confirm_delete.html'
    success_url = reverse_lazy('finance:income_list')


# ---------------------------------------------------------------------------
# Xarajatlar
# ---------------------------------------------------------------------------
class ExpenseListView(OwnerMixin, ListView):
    model = Expense
    template_name = 'finance/expense_list.html'
    context_object_name = 'items'
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related('category', 'payment_type')
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(note__icontains=q) | Q(category__name__icontains=q)
            )
        return qs


class ExpenseCreateView(OwnerFormMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'finance/transaction_form.html'
    success_url = reverse_lazy('finance:expense_list')
    extra_context = {'title': "Xarajat qo'shish", 'kind': 'expense'}

    def form_valid(self, form):
        messages.success(self.request, "Xarajat qo'shildi.")
        return super().form_valid(form)


class ExpenseUpdateView(OwnerFormMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'finance/transaction_form.html'
    success_url = reverse_lazy('finance:expense_list')
    extra_context = {'title': 'Xarajatni tahrirlash', 'kind': 'expense'}


class ExpenseDeleteView(OwnerMixin, DeleteView):
    model = Expense
    template_name = 'finance/confirm_delete.html'
    success_url = reverse_lazy('finance:expense_list')


# ---------------------------------------------------------------------------
# Qarzlar — "Qarz daftari" (kontakt + operatsiyalar)
# Qarz view'lari finance/debt_views.py da (uzunligi tufayli ajratildi).
# ---------------------------------------------------------------------------
from .debt_views import *  # noqa: E402,F401,F403


# ---------------------------------------------------------------------------
# Kategoriyalar
# ---------------------------------------------------------------------------
class CategoryListView(OwnerMixin, ListView):
    model = Category
    template_name = 'finance/category_list.html'
    context_object_name = 'items'


class CategoryCreateView(OwnerFormMixin, CreateView):
    model = Category
    form_class = CategoryForm
    template_name = 'finance/simple_form.html'
    success_url = reverse_lazy('finance:category_list')
    extra_context = {'title': "Kategoriya qo'shish"}


class CategoryUpdateView(OwnerFormMixin, UpdateView):
    model = Category
    form_class = CategoryForm
    template_name = 'finance/simple_form.html'
    success_url = reverse_lazy('finance:category_list')
    extra_context = {'title': 'Kategoriyani tahrirlash'}


class CategoryDeleteView(OwnerMixin, DeleteView):
    model = Category
    template_name = 'finance/confirm_delete.html'
    success_url = reverse_lazy('finance:category_list')


# ---------------------------------------------------------------------------
# To'lov turlari
# ---------------------------------------------------------------------------
class PaymentTypeListView(OwnerMixin, ListView):
    model = PaymentType
    template_name = 'finance/payment_type_list.html'
    context_object_name = 'items'


class PaymentTypeCreateView(OwnerFormMixin, CreateView):
    model = PaymentType
    form_class = PaymentTypeForm
    template_name = 'finance/simple_form.html'
    success_url = reverse_lazy('finance:payment_type_list')
    extra_context = {'title': "To'lov turi qo'shish"}


class PaymentTypeUpdateView(OwnerFormMixin, UpdateView):
    model = PaymentType
    form_class = PaymentTypeForm
    template_name = 'finance/simple_form.html'
    success_url = reverse_lazy('finance:payment_type_list')
    extra_context = {'title': "To'lov turini tahrirlash"}


class PaymentTypeDeleteView(OwnerMixin, DeleteView):
    model = PaymentType
    template_name = 'finance/confirm_delete.html'
    success_url = reverse_lazy('finance:payment_type_list')


# ---------------------------------------------------------------------------
# Budjet (oylik limit)
# ---------------------------------------------------------------------------
class BudgetListView(OwnerMixin, ListView):
    model = Budget
    template_name = 'finance/budget_list.html'
    context_object_name = 'items'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from dashboard.services import budget_progress
        ctx['progress'] = budget_progress(self.request.user)
        return ctx


class BudgetCreateView(OwnerFormMixin, CreateView):
    model = Budget
    form_class = BudgetForm
    template_name = 'finance/simple_form.html'
    success_url = reverse_lazy('finance:budget_list')
    extra_context = {'title': "Budjet qo'shish"}

    def form_valid(self, form):
        messages.success(self.request, "Budjet qo'shildi.")
        return super().form_valid(form)


class BudgetUpdateView(OwnerFormMixin, UpdateView):
    model = Budget
    form_class = BudgetForm
    template_name = 'finance/simple_form.html'
    success_url = reverse_lazy('finance:budget_list')
    extra_context = {'title': 'Budjetni tahrirlash'}


class BudgetDeleteView(OwnerMixin, DeleteView):
    model = Budget
    template_name = 'finance/confirm_delete.html'
    success_url = reverse_lazy('finance:budget_list')
