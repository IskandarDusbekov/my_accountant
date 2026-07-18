from django.urls import path

from . import views

app_name = 'finance'

urlpatterns = [
    # Daromadlar
    path('income/', views.IncomeListView.as_view(), name='income_list'),
    path('income/add/', views.IncomeCreateView.as_view(), name='income_add'),
    path('income/<int:pk>/edit/', views.IncomeUpdateView.as_view(), name='income_edit'),
    path('income/<int:pk>/delete/', views.IncomeDeleteView.as_view(), name='income_delete'),

    # Xarajatlar
    path('expense/', views.ExpenseListView.as_view(), name='expense_list'),
    path('expense/add/', views.ExpenseCreateView.as_view(), name='expense_add'),
    path('expense/<int:pk>/edit/', views.ExpenseUpdateView.as_view(), name='expense_edit'),
    path('expense/<int:pk>/delete/', views.ExpenseDeleteView.as_view(), name='expense_delete'),

    # Qarzlar — kontaktlar (URL'da UUID — ketma-ket ID emas)
    path('debts/', views.debt_list, name='debt_list'),
    path('debts/new/', views.contact_create, name='debt_add'),
    path('debts/<uuid:uuid>/', views.contact_detail, name='debt_detail'),
    path('debts/<uuid:uuid>/delete/', views.contact_delete, name='debt_delete'),
    # Operatsiyalar (egaga bog'langan, UUID kontakt orqali)
    path('debts/<uuid:uuid>/entry/add/', views.entry_add, name='debt_entry_add'),
    path('debts/entry/<int:pk>/edit/', views.entry_edit, name='debt_entry_edit'),
    path('debts/entry/<int:pk>/delete/', views.entry_delete, name='debt_entry_delete'),
    # Ulash
    path('debts/<uuid:uuid>/link/', views.link_request, name='debt_link'),
    path('debts/<uuid:uuid>/link/respond/', views.link_respond, name='debt_link_respond'),
    path('debts/<uuid:uuid>/link/disconnect/', views.link_disconnect, name='debt_link_disconnect'),
    # Uzish (settle)
    path('debts/<uuid:uuid>/settle/', views.settle_request, name='debt_settle'),
    path('debts/<uuid:uuid>/settle/confirm/', views.settle_confirm, name='debt_settle_confirm'),
    path('debts/<uuid:uuid>/settle/cancel/', views.settle_cancel, name='debt_settle_cancel'),

    # Kategoriyalar
    path('categories/', views.CategoryListView.as_view(), name='category_list'),
    path('categories/add/', views.CategoryCreateView.as_view(), name='category_add'),
    path('categories/<int:pk>/edit/', views.CategoryUpdateView.as_view(), name='category_edit'),
    path('categories/<int:pk>/delete/', views.CategoryDeleteView.as_view(), name='category_delete'),

    # Budjet
    path('budgets/', views.BudgetListView.as_view(), name='budget_list'),
    path('budgets/add/', views.BudgetCreateView.as_view(), name='budget_add'),
    path('budgets/<int:pk>/edit/', views.BudgetUpdateView.as_view(), name='budget_edit'),
    path('budgets/<int:pk>/delete/', views.BudgetDeleteView.as_view(), name='budget_delete'),

    # To'lov turlari
    path('payment-types/', views.PaymentTypeListView.as_view(), name='payment_type_list'),
    path('payment-types/add/', views.PaymentTypeCreateView.as_view(), name='payment_type_add'),
    path('payment-types/<int:pk>/edit/', views.PaymentTypeUpdateView.as_view(), name='payment_type_edit'),
    path('payment-types/<int:pk>/delete/', views.PaymentTypeDeleteView.as_view(), name='payment_type_delete'),
]
