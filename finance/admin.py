from django.contrib import admin

from .models import (
    Budget, Category, DebtContact, DebtEntry, ExchangeRate, Expense, Income,
    PaymentType,
)


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ('user', 'category', 'amount', 'currency')
    list_filter = ('currency',)


@admin.register(ExchangeRate)
class ExchangeRateAdmin(admin.ModelAdmin):
    list_display = ('code', 'rate', 'diff', 'date', 'fetched_at')
    list_filter = ('code',)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'kind', 'user')
    list_filter = ('kind',)
    search_fields = ('name',)


@admin.register(PaymentType)
class PaymentTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'user')
    search_fields = ('name',)


@admin.register(Income)
class IncomeAdmin(admin.ModelAdmin):
    list_display = ('amount', 'currency', 'category', 'date', 'user')
    list_filter = ('currency', 'date')
    date_hierarchy = 'date'


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('amount', 'currency', 'category', 'date', 'user')
    list_filter = ('currency', 'date')
    date_hierarchy = 'date'


class DebtEntryInline(admin.TabularInline):
    model = DebtEntry
    extra = 0
    fields = ('direction', 'amount', 'currency', 'date', 'added_by', 'image')


@admin.register(DebtContact)
class DebtContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'nets_display', 'status', 'link_status', 'linked_user')
    list_filter = ('status', 'link_status')
    search_fields = ('name', 'user__username', 'linked_user__username')
    inlines = (DebtEntryInline,)

    @admin.display(description='Sof qoldiq')
    def nets_display(self, obj):
        nets = obj.nets()
        if not nets:
            return '0'
        return ', '.join(f'{v:,.0f} {c}' for c, v in nets.items())


@admin.register(DebtEntry)
class DebtEntryAdmin(admin.ModelAdmin):
    list_display = ('contact', 'direction', 'amount', 'currency', 'date', 'added_by')
    list_filter = ('direction', 'currency')
    search_fields = ('contact__name',)
