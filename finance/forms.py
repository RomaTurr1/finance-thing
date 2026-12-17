from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from .models import Category, Transaction


class RegisterForm(UserCreationForm):
    """Форма регистрации нового пользователя с дополнительными полями профиля."""

    email = forms.EmailField(required=True, label='Электронная почта')
    first_name = forms.CharField(max_length=150, required=False, label='Имя')
    last_name = forms.CharField(max_length=150, required=False, label='Фамилия')

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')


class CategoryForm(forms.ModelForm):
    """Форма создания и редактирования категории."""

    class Meta:
        model = Category
        fields = ('name', 'operation_type', 'description')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Например: Продукты'}),
            'operation_type': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Необязательное описание'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        name = cleaned_data.get('name')
        operation_type = cleaned_data.get('operation_type')
        if self.user and name and operation_type:
            qs = Category.objects.filter(
                user=self.user,
                name__iexact=name.strip(),
                operation_type=operation_type,
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError('У вас уже есть категория с таким названием и типом.')
        return cleaned_data


class TransactionForm(forms.ModelForm):
    """Форма создания и редактирования финансовой операции."""

    class Meta:
        model = Transaction
        fields = (
            'operation_type',
            'category',
            'title',
            'amount',
            'date',
            'payment_method',
            'notes',
        )
        widgets = {
            'operation_type': forms.Select(attrs={'class': 'form-select'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Например: Покупка продуктов'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '0.00'}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}, format='%Y-%m-%d'),
            'payment_method': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Дополнительные детали'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields['date'].input_formats = ['%Y-%m-%d']
        if user is not None:
            self.fields['category'].queryset = Category.objects.filter(user=user)
        else:
            self.fields['category'].queryset = Category.objects.none()

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is not None and amount <= 0:
            raise ValidationError('Сумма операции должна быть положительной (больше 0).')
        return amount

    def clean(self):
        cleaned_data = super().clean()
        operation_type = cleaned_data.get('operation_type')
        category = cleaned_data.get('category')
        if category and operation_type and category.operation_type != operation_type:
            self.add_error(
                'category',
                f'Категория «{category.name}» предназначена для типа «{category.get_operation_type_display()}», '
                f'а не для выбранного типа операции.',
            )
        return cleaned_data
