from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Avg, Count, Max, Min, ProtectedError, Q, Sum
from django.db.models.functions import Coalesce, TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import CategoryForm, RegisterForm, TransactionForm
from .models import Category, Transaction

DEFAULT_CATEGORIES = [
    ('Зарплата', 'income', 'Основной доход'),
    ('Фриланс', 'income', 'Дополнительный заработок'),
    ('Продукты', 'expense', 'Покупки в супермаркетах и магазинах'),
    ('Транспорт', 'expense', 'Общественный транспорт, такси, топливо'),
    ('Жильё и ЖКХ', 'expense', 'Аренда, коммунальные услуги, интернет'),
    ('Развлечения', 'expense', 'Кино, кафе, подписки и досуг'),
]


def _create_default_categories(user):
    """Создаёт базовый набор категорий для нового пользователя."""
    Category.objects.bulk_create(
        [
            Category(user=user, name=name, operation_type=op_type, description=desc)
            for name, op_type, desc in DEFAULT_CATEGORIES
        ]
    )


def home(request):
    """Главная страница приложения."""
    context = {}
    if request.user.is_authenticated:
        user_tx = Transaction.objects.filter(user=request.user).select_related('category')
        totals = user_tx.aggregate(
            total_income=Coalesce(Sum('amount', filter=Q(operation_type='income')), Decimal('0.00')),
            total_expense=Coalesce(Sum('amount', filter=Q(operation_type='expense')), Decimal('0.00')),
            total_count=Count('id'),
        )
        balance = totals['total_income'] - totals['total_expense']

        today = date.today()
        month_start = today.replace(day=1)
        month_totals = user_tx.filter(date__gte=month_start).aggregate(
            month_income=Coalesce(Sum('amount', filter=Q(operation_type='income')), Decimal('0.00')),
            month_expense=Coalesce(Sum('amount', filter=Q(operation_type='expense')), Decimal('0.00')),
        )

        context.update(
            {
                'balance': balance,
                'total_income': totals['total_income'],
                'total_expense': totals['total_expense'],
                'total_count': totals['total_count'],
                'month_income': month_totals['month_income'],
                'month_expense': month_totals['month_expense'],
                'recent_transactions': user_tx[:5],
            }
        )
    return render(request, 'finance/home.html', context)


def register_view(request):
    """Регистрация нового пользователя."""
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            _create_default_categories(user)
            login(request, user)
            messages.success(request, 'Регистрация прошла успешно! Добро пожаловать.')
            return redirect('home')
    else:
        form = RegisterForm()
    return render(request, 'registration/register.html', {'form': form})


@login_required
def profile_view(request):
    """Личный кабинет пользователя."""
    user_tx = Transaction.objects.filter(user=request.user)
    summary = user_tx.aggregate(
        total_income=Coalesce(Sum('amount', filter=Q(operation_type='income')), Decimal('0.00')),
        total_expense=Coalesce(Sum('amount', filter=Q(operation_type='expense')), Decimal('0.00')),
        tx_count=Count('id'),
    )
    categories_count = Category.objects.filter(user=request.user).count()
    context = {
        'balance': summary['total_income'] - summary['total_expense'],
        'total_income': summary['total_income'],
        'total_expense': summary['total_expense'],
        'tx_count': summary['tx_count'],
        'categories_count': categories_count,
    }
    return render(request, 'finance/profile.html', context)


@login_required
def transaction_list(request):
    """Список операций с поиском, фильтрацией и сортировкой через GET."""
    queryset = Transaction.objects.filter(user=request.user).select_related('category')
    categories = Category.objects.filter(user=request.user)

    query = request.GET.get('q', '').strip()
    op_type = request.GET.get('operation_type', '').strip()
    category_id = request.GET.get('category', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()
    sort = request.GET.get('sort', '-date').strip()

    if query:
        queryset = queryset.filter(Q(title__icontains=query) | Q(notes__icontains=query))
    if op_type in ('income', 'expense'):
        queryset = queryset.filter(operation_type=op_type)
    if category_id.isdigit():
        queryset = queryset.filter(category_id=int(category_id))
    if date_from:
        queryset = queryset.filter(date__gte=date_from)
    if date_to:
        queryset = queryset.filter(date__lte=date_to)

    allowed_sorts = {
        '-date': ('-date', '-created_at'),
        'date': ('date', 'created_at'),
        '-amount': ('-amount', '-date'),
        'amount': ('amount', '-date'),
        'title': ('title', '-date'),
    }
    order_fields = allowed_sorts.get(sort, ('-date', '-created_at'))
    queryset = queryset.order_by(*order_fields)

    filtered_totals = queryset.aggregate(
        income_sum=Coalesce(Sum('amount', filter=Q(operation_type='income')), Decimal('0.00')),
        expense_sum=Coalesce(Sum('amount', filter=Q(operation_type='expense')), Decimal('0.00')),
        count=Count('id'),
    )

    has_filters = any([query, op_type, category_id, date_from, date_to])

    context = {
        'transactions': queryset,
        'categories': categories,
        'q': query,
        'operation_type': op_type,
        'selected_category': category_id,
        'date_from': date_from,
        'date_to': date_to,
        'sort': sort,
        'has_filters': has_filters,
        'filtered_income': filtered_totals['income_sum'],
        'filtered_expense': filtered_totals['expense_sum'],
        'filtered_count': filtered_totals['count'],
    }
    return render(request, 'finance/transaction_list.html', context)


class TransactionDetailView(LoginRequiredMixin, DetailView):
    """Подробная страница финансовой операции (CBV)."""

    model = Transaction
    template_name = 'finance/transaction_detail.html'
    context_object_name = 'transaction'

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user).select_related('category')


@login_required
def transaction_create(request):
    """Создание новой финансовой операции."""
    if request.method == 'POST':
        form = TransactionForm(request.POST, user=request.user)
        if form.is_valid():
            tx = form.save(commit=False)
            tx.user = request.user
            tx.save()
            messages.success(request, 'Операция успешно добавлена.')
            return redirect('transaction_list')
    else:
        initial = {'date': date.today()}
        form = TransactionForm(user=request.user, initial=initial)
    return render(
        request,
        'finance/transaction_form.html',
        {'form': form, 'page_title': 'Добавить операцию', 'is_edit': False},
    )


@login_required
def transaction_update(request, pk):
    """Редактирование существующей операции (только владелец)."""
    tx = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == 'POST':
        form = TransactionForm(request.POST, instance=tx, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Операция успешно обновлена.')
            return redirect('transaction_detail', pk=tx.pk)
    else:
        form = TransactionForm(instance=tx, user=request.user)
    return render(
        request,
        'finance/transaction_form.html',
        {'form': form, 'transaction': tx, 'page_title': 'Редактировать операцию', 'is_edit': True},
    )


@login_required
def transaction_delete(request, pk):
    """Удаление операции (только владелец, подтверждение через POST)."""
    tx = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == 'POST':
        tx.delete()
        messages.success(request, 'Операция удалена.')
        return redirect('transaction_list')
    return render(request, 'finance/transaction_confirm_delete.html', {'transaction': tx})


class CategoryListView(LoginRequiredMixin, ListView):
    """Список категорий пользователя с количеством операций и общей суммой (CBV + annotate)."""

    model = Category
    template_name = 'finance/category_list.html'
    context_object_name = 'categories'

    def get_queryset(self):
        return (
            Category.objects.filter(user=self.request.user)
            .annotate(
                ops_count=Count('transactions'),
                total_amount=Coalesce(Sum('transactions__amount'), Decimal('0.00')),
            )
            .order_by('operation_type', 'name')
        )


class CategoryDetailView(LoginRequiredMixin, DetailView):
    """Подробная страница категории со списком связанных операций (CBV)."""

    model = Category
    template_name = 'finance/category_detail.html'
    context_object_name = 'category'

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tx_qs = self.object.transactions.filter(user=self.request.user)
        stats = tx_qs.aggregate(
            total=Coalesce(Sum('amount'), Decimal('0.00')),
            avg=Coalesce(Avg('amount'), Decimal('0.00')),
            count=Count('id'),
        )
        context['transactions'] = tx_qs
        context['stats'] = stats
        return context


class CategoryCreateView(LoginRequiredMixin, CreateView):
    """Создание категории (CBV)."""

    model = Category
    form_class = CategoryForm
    template_name = 'finance/category_form.html'
    success_url = reverse_lazy('category_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, 'Категория успешно создана.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Новая категория'
        return context


class CategoryUpdateView(LoginRequiredMixin, UpdateView):
    """Редактирование категории (CBV)."""

    model = Category
    form_class = CategoryForm
    template_name = 'finance/category_form.html'
    success_url = reverse_lazy('category_list')

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, 'Категория обновлена.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Редактировать категорию'
        return context


class CategoryDeleteView(LoginRequiredMixin, DeleteView):
    """Удаление категории с защитой от удаления используемой категории (CBV)."""

    model = Category
    template_name = 'finance/category_confirm_delete.html'
    success_url = reverse_lazy('category_list')

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        try:
            self.object.delete()
            messages.success(request, 'Категория удалена.')
            return redirect(self.success_url)
        except ProtectedError:
            messages.error(
                request,
                f'Нельзя удалить категорию «{self.object.name}», так как в ней есть операции. '
                'Сначала удалите или перенесите связанные операции.',
            )
            return redirect('category_detail', pk=self.object.pk)


@login_required
def statistics_view(request):
    """Статистика доходов и расходов за выбранный период (aggregate + annotate)."""
    today = date.today()
    period = request.GET.get('period', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()

    if period == 'month':
        date_from = today.replace(day=1).isoformat()
        date_to = today.isoformat()
    elif period == 'quarter':
        date_from = (today - timedelta(days=90)).isoformat()
        date_to = today.isoformat()
    elif period == 'year':
        date_from = today.replace(month=1, day=1).isoformat()
        date_to = today.isoformat()
    elif period == 'all':
        date_from = ''
        date_to = ''

    qs = Transaction.objects.filter(user=request.user)
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)

    # Общие показатели через aggregate() (Count, Sum, Avg, Min, Max)
    overall = qs.aggregate(
        total_count=Count('id'),
        total_income=Coalesce(Sum('amount', filter=Q(operation_type='income')), Decimal('0.00')),
        total_expense=Coalesce(Sum('amount', filter=Q(operation_type='expense')), Decimal('0.00')),
        expense_count=Count('id', filter=Q(operation_type='expense')),
        avg_expense=Avg('amount', filter=Q(operation_type='expense')),
        min_expense=Min('amount', filter=Q(operation_type='expense')),
        max_expense=Max('amount', filter=Q(operation_type='expense')),
        income_count=Count('id', filter=Q(operation_type='income')),
        avg_income=Avg('amount', filter=Q(operation_type='income')),
        min_income=Min('amount', filter=Q(operation_type='income')),
        max_income=Max('amount', filter=Q(operation_type='income')),
    )

    balance = overall['total_income'] - overall['total_expense']

    # Группировка по категориям через annotate()
    expense_by_category = (
        qs.filter(operation_type='expense')
        .values('category__id', 'category__name')
        .annotate(
            total=Sum('amount'),
            ops_count=Count('id'),
            avg_amount=Avg('amount'),
        )
        .order_by('-total')
    )

    income_by_category = (
        qs.filter(operation_type='income')
        .values('category__id', 'category__name')
        .annotate(
            total=Sum('amount'),
            ops_count=Count('id'),
            avg_amount=Avg('amount'),
        )
        .order_by('-total')
    )

    # Добавляем процент доли для удобного отображения в таблице и прогресс-барах
    expense_categories_list = []
    for item in expense_by_category:
        pct = (
            round(float(item['total']) / float(overall['total_expense']) * 100, 1)
            if overall['total_expense'] > 0
            else 0
        )
        item['percent'] = pct
        expense_categories_list.append(item)

    income_categories_list = []
    for item in income_by_category:
        pct = (
            round(float(item['total']) / float(overall['total_income']) * 100, 1)
            if overall['total_income'] > 0
            else 0
        )
        item['percent'] = pct
        income_categories_list.append(item)

    # Помесячная динамика через annotate(TruncMonth)
    monthly_stats = (
        qs.annotate(month=TruncMonth('date'))
        .values('month')
        .annotate(
            income=Coalesce(Sum('amount', filter=Q(operation_type='income')), Decimal('0.00')),
            expense=Coalesce(Sum('amount', filter=Q(operation_type='expense')), Decimal('0.00')),
            ops_count=Count('id'),
        )
        .order_by('-month')
    )

    context = {
        'overall': overall,
        'balance': balance,
        'expense_by_category': expense_categories_list,
        'income_by_category': income_categories_list,
        'monthly_stats': monthly_stats,
        'date_from': date_from,
        'date_to': date_to,
        'period': period,
    }
    return render(request, 'finance/statistics.html', context)
