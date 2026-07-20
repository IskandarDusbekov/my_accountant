"""Administrator paneli — foydalanuvchilarni boshqarish va texnik amallar."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import LoginHistory, User
from accounts.services import seed_defaults_for_user
from finance.models import DebtContact, Expense, Income

from .decorators import admin_required
from .services import user_finance_summary


@admin_required
def users_list(request):
    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    role = request.GET.get('role', '')

    users = User.objects.all().order_by('-date_joined')
    if q:
        users = users.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q)
            | Q(last_name__icontains=q) | Q(phone__icontains=q)
        )
    if status in dict(User.Status.choices):
        users = users.filter(status=status)
    if role in dict(User.Role.choices):
        users = users.filter(role=role)

    users = users.annotate(
        income_count=Count('income', distinct=True),
        expense_count=Count('expense', distinct=True),
    )

    paginator = Paginator(users, 25)
    page = paginator.get_page(request.GET.get('page'))

    return render(request, 'dashboard/admin_users.html', {
        'page_obj': page, 'items': page.object_list, 'is_paginated': page.has_other_pages(),
        'q': q, 'status': status, 'role': role,
        'status_choices': User.Status.choices, 'role_choices': User.Role.choices,
        'total_found': paginator.count,
    })


@admin_required
def user_detail(request, pk):
    user = get_object_or_404(User, pk=pk)
    return render(request, 'dashboard/admin_user_detail.html', {
        'u': user,
        'summary': user_finance_summary(user),
        'logins': LoginHistory.objects.filter(user=user).order_by('-created_at')[:10],
        'contacts': DebtContact.objects.filter(user=user).count(),
        'incomes': Income.objects.filter(user=user).count(),
        'expenses': Expense.objects.filter(user=user).count(),
    })


@admin_required
@require_POST
def user_action(request, pk):
    """Foydalanuvchi ustidan amallar: faollashtirish, bloklash, rol o'zgartirish."""
    user = get_object_or_404(User, pk=pk)
    action = request.POST.get('action')

    # Xavfsizlik: superuser va o'zini o'zgartirishga yo'l qo'ymaymiz
    if user.is_superuser and not request.user.is_superuser:
        messages.error(request, "Superuser'ni o'zgartira olmaysiz.")
        return redirect('dashboard:admin_user_detail', pk=pk)
    if user.pk == request.user.pk and action in ('block', 'make_user'):
        messages.error(request, "O'zingizni bloklay/o'zgartira olmaysiz.")
        return redirect('dashboard:admin_user_detail', pk=pk)

    if action == 'approve':
        user.status = User.Status.APPROVED
        user.save(update_fields=['status'])
        seed_defaults_for_user(user)
        messages.success(request, f'{user} faollashtirildi.')
    elif action == 'block':
        user.status = User.Status.REJECTED
        user.save(update_fields=['status'])
        messages.warning(request, f'{user} bloklandi.')
    elif action == 'make_admin':
        user.role = User.Role.ADMIN
        user.save(update_fields=['role'])
        messages.success(request, f'{user} administrator qilindi.')
    elif action == 'make_user':
        user.role = User.Role.USER
        user.save(update_fields=['role'])
        messages.info(request, f'{user} oddiy foydalanuvchi qilindi.')
    elif action == 'unlink_telegram':
        user.telegram_chat_id = ''
        user.telegram_link_token = ''
        user.save(update_fields=['telegram_chat_id', 'telegram_link_token'])
        messages.info(request, 'Telegram uzildi.')
    else:
        messages.error(request, "Noma'lum amal.")

    return redirect('dashboard:admin_user_detail', pk=pk)


@admin_required
@require_POST
def run_task(request):
    """Texnik amallar: kursni yangilash / eslatmalarni yuborish."""
    task = request.POST.get('task')
    if task == 'refresh_rates':
        from finance import rates
        obj = rates.refresh('USD')
        if obj:
            messages.success(request, f"Kurs yangilandi: 1$ = {obj.rate} so'm ({obj.date})")
        else:
            messages.error(request, "Kursni olishda xato (tarmoq yoki API).")
    elif task == 'send_reminders':
        from django.core.management import call_command
        try:
            call_command('send_debt_reminders')
            messages.success(request, 'Qarz eslatmalari yuborildi.')
        except Exception as exc:  # noqa: BLE001
            messages.error(request, f'Xato: {exc}')
    else:
        messages.error(request, "Noma'lum vazifa.")
    return redirect('dashboard:admin_panel')
