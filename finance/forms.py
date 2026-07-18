from django import forms

from .models import (
    Budget, Category, DebtContact, DebtEntry, Expense, Income, PaymentType,
)

INPUT_CLS = 'field-input'


class StyledModelForm(forms.ModelForm):
    """Barcha maydonlarga Tailwind klasslarini beradi va user bo'yicha
    kategoriya/to'lov turlarini filtrlaydi."""

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                continue
            css = INPUT_CLS
            if isinstance(widget, (forms.DateInput,)):
                widget.input_type = 'date'
            widget.attrs['class'] = css

        if user is not None:
            if 'category' in self.fields:
                self.fields['category'].queryset = Category.objects.filter(
                    user=user
                )
            if 'payment_type' in self.fields:
                self.fields['payment_type'].queryset = (
                    PaymentType.objects.filter(user=user)
                )

    def save(self, commit=True):
        obj = super().save(commit=False)
        has_user = any(f.name == 'user' for f in obj._meta.fields)
        if self.user is not None and not obj.pk and has_user:
            obj.user = self.user
        if commit:
            obj.save()
        return obj


class DateInput(forms.DateInput):
    input_type = 'date'


class IncomeForm(StyledModelForm):
    class Meta:
        model = Income
        fields = ('amount', 'currency', 'date', 'category', 'payment_type', 'note')
        widgets = {'date': DateInput(), 'note': forms.Textarea(attrs={'rows': 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'category' in self.fields:
            self.fields['category'].queryset = self.fields['category'].queryset.filter(
                kind=Category.Kind.INCOME
            )


class ExpenseForm(StyledModelForm):
    class Meta:
        model = Expense
        fields = ('amount', 'currency', 'date', 'category', 'payment_type', 'note')
        widgets = {'date': DateInput(), 'note': forms.Textarea(attrs={'rows': 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'category' in self.fields:
            self.fields['category'].queryset = self.fields['category'].queryset.filter(
                kind=Category.Kind.EXPENSE
            )


class DebtContactForm(StyledModelForm):
    class Meta:
        model = DebtContact
        fields = ('name',)


class DebtEntryForm(StyledModelForm):
    """Qarz operatsiyasi. counterparty=True bo'lsa (ulangan qarshi tomon uchun)
    faqat 'Qarz oldim' — ya'ni egasi nuqtai nazaridan GAVE — mavjud bo'ladi.
    Bu qarshi tomonga faqat o'z qarzini tan olishga ruxsat beradi, kamaytirishga emas.
    """

    class Meta:
        model = DebtEntry
        fields = ('direction', 'amount', 'currency', 'date', 'note', 'image')
        widgets = {
            'date': DateInput(),
            'note': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, counterparty=False, **kwargs):
        self.counterparty = counterparty
        super().__init__(*args, **kwargs)
        # ImageField widget'iga field-input klassi mos kelmaydi
        self.fields['image'].widget.attrs['class'] = (
            'block w-full text-sm file:mr-3 file:py-2 file:px-4 file:rounded-lg '
            'file:border-0 file:bg-indigo-50 file:text-indigo-600 '
            'dark:file:bg-indigo-950/40 dark:file:text-indigo-300'
        )
        if counterparty:
            # Qarshi tomon faqat "qarz oldim" (GAVE) deb belgilay oladi
            self.fields['direction'].choices = [
                (DebtEntry.Direction.GAVE, 'Qarz oldim'),
            ]
            self.fields['direction'].initial = DebtEntry.Direction.GAVE

    def clean_direction(self):
        direction = self.cleaned_data['direction']
        if self.counterparty and direction != DebtEntry.Direction.GAVE:
            raise forms.ValidationError('Siz faqat "qarz oldim" qo\'sha olasiz.')
        return direction


class BudgetForm(StyledModelForm):
    class Meta:
        model = Budget
        fields = ('category', 'amount', 'currency')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Budjet faqat xarajat kategoriyalari uchun
        if 'category' in self.fields and self.user is not None:
            self.fields['category'].queryset = Category.objects.filter(
                user=self.user, kind=Category.Kind.EXPENSE,
            )


class CategoryForm(StyledModelForm):
    class Meta:
        model = Category
        fields = ('name', 'kind', 'icon')


class PaymentTypeForm(StyledModelForm):
    class Meta:
        model = PaymentType
        fields = ('name',)
