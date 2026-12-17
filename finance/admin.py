from django.contrib import admin

from .models import Category, Transaction


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'operation_type', 'user', 'created_at')
    list_filter = ('operation_type', 'user')
    search_fields = ('name', 'description', 'user__username')
    ordering = ('user', 'operation_type', 'name')


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'operation_type',
        'amount',
        'category',
        'payment_method',
        'date',
        'user',
    )
    list_filter = ('operation_type', 'payment_method', 'category', 'date', 'user')
    search_fields = ('title', 'notes', 'category__name', 'user__username')
    date_hierarchy = 'date'
    ordering = ('-date', '-created_at')
