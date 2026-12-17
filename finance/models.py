from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models

OPERATION_TYPE_CHOICES = [
    ('income', 'Доход'),
    ('expense', 'Расход'),
]

PAYMENT_METHOD_CHOICES = [
    ('card', 'Банковская карта'),
    ('cash', 'Наличные'),
    ('transfer', 'Перевод'),
]


class Category(models.Model):
    """Категория доходов или расходов, принадлежащая пользователю."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='categories',
        verbose_name='Пользователь',
    )
    name = models.CharField(max_length=100, verbose_name='Название')
    operation_type = models.CharField(
        max_length=10,
        choices=OPERATION_TYPE_CHOICES,
        default='expense',
        verbose_name='Тип операции',
    )
    description = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Описание',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['operation_type', 'name']
        unique_together = ('user', 'name', 'operation_type')

    def __str__(self):
        return f'{self.name} ({self.get_operation_type_display()})'


class Transaction(models.Model):
    """Финансовая операция (доход или расход) пользователя."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='transactions',
        verbose_name='Пользователь',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='transactions',
        verbose_name='Категория',
    )
    operation_type = models.CharField(
        max_length=10,
        choices=OPERATION_TYPE_CHOICES,
        verbose_name='Тип операции',
    )
    payment_method = models.CharField(
        max_length=15,
        choices=PAYMENT_METHOD_CHOICES,
        default='card',
        verbose_name='Способ оплаты',
    )
    title = models.CharField(max_length=200, verbose_name='Название операции')
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name='Сумма (₽)',
    )
    date = models.DateField(verbose_name='Дата операции')
    notes = models.TextField(blank=True, verbose_name='Комментарий')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлена')

    class Meta:
        verbose_name = 'Операция'
        verbose_name_plural = 'Операции'
        ordering = ['-date', '-created_at']

    def clean(self):
        super().clean()
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({'amount': 'Сумма операции должна быть больше нуля.'})
        if self.category_id and self.operation_type:
            if self.category.operation_type != self.operation_type:
                raise ValidationError(
                    {
                        'category': (
                            f'Категория «{self.category.name}» относится к типу '
                            f'«{self.category.get_operation_type_display()}» и не подходит '
                            f'для операции типа «{self.get_operation_type_display()}».'
                        )
                    }
                )

    def __str__(self):
        sign = '+' if self.operation_type == 'income' else '-'
        return f'{self.title}: {sign}{self.amount} ₽ ({self.date})'
