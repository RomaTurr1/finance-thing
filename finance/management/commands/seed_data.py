from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from finance.models import Category, Transaction


class Command(BaseCommand):
    help = 'Заполняет базу данных тестовыми пользователями, категориями и финансовыми операциями.'

    def handle(self, *args, **options):
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@fintrack.local',
                'is_staff': True,
                'is_superuser': True,
                'first_name': 'Администратор',
            },
        )
        if created:
            admin_user.set_password('AdminPass123!')
            admin_user.save()

        ivan, created = User.objects.get_or_create(
            username='ivan',
            defaults={
                'email': 'ivan@example.com',
                'first_name': 'Иван',
                'last_name': 'Петров',
            },
        )
        if created:
            ivan.set_password('TestPass123!')
            ivan.save()

        maria, created = User.objects.get_or_create(
            username='maria',
            defaults={
                'email': 'maria@example.com',
                'first_name': 'Мария',
                'last_name': 'Сидорова',
            },
        )
        if created:
            maria.set_password('TestPass123!')
            maria.save()

        today = date.today()

        ivan_categories_spec = [
            ('Зарплата', 'income', 'Основная работа'),
            ('Фриланс', 'income', 'Проектная подработка'),
            ('Продукты', 'expense', 'Супермаркеты и рынки'),
            ('Транспорт', 'expense', 'Такси, метро, бензин'),
            ('Жильё и ЖКХ', 'expense', 'Аренда и коммунальные услуги'),
            ('Развлечения', 'expense', 'Кино, кафе, подписки'),
        ]
        ivan_cats = {}
        for name, op_type, desc in ivan_categories_spec:
            cat, _ = Category.objects.get_or_create(
                user=ivan,
                name=name,
                operation_type=op_type,
                defaults={'description': desc},
            )
            ivan_cats[(name, op_type)] = cat

        if not Transaction.objects.filter(user=ivan).exists():
            ivan_txs = [
                ('Зарплата за месяц', 'income', 'Зарплата', Decimal('85000.00'), today - timedelta(days=25), 'transfer', 'Аванс и основная часть'),
                ('Верстка лендинга', 'income', 'Фриланс', Decimal('18000.00'), today - timedelta(days=12), 'transfer', 'Заказ на фрилансе'),
                ('Премия за проект', 'income', 'Зарплата', Decimal('15000.00'), today - timedelta(days=3), 'card', 'Квартальная премия'),
                ('Оплата аренды квартиры', 'expense', 'Жильё и ЖКХ', Decimal('32000.00'), today - timedelta(days=24), 'transfer', 'Ежемесячный платёж'),
                ('Коммунальные услуги', 'expense', 'Жильё и ЖКХ', Decimal('4850.00'), today - timedelta(days=20), 'card', 'Свет, вода, интернет'),
                ('Покупка в Пятёрочке', 'expense', 'Продукты', Decimal('2340.50'), today - timedelta(days=18), 'card', 'Продукты на неделю'),
                ('Фермерский рынок', 'expense', 'Продукты', Decimal('1650.00'), today - timedelta(days=10), 'cash', 'Овощи и фрукты'),
                ('Заправка АЗС', 'expense', 'Транспорт', Decimal('2800.00'), today - timedelta(days=14), 'card', 'Полный бак'),
                ('Поездка на такси', 'expense', 'Транспорт', Decimal('540.00'), today - timedelta(days=6), 'card', 'Вечерняя поездка'),
                ('Ужин в кафе', 'expense', 'Развлечения', Decimal('1950.00'), today - timedelta(days=5), 'card', 'Встреча с друзьями'),
                ('Билеты в кино', 'expense', 'Развлечения', Decimal('900.00'), today - timedelta(days=2), 'card', 'Премьера фильма'),
                ('Продукты у дома', 'expense', 'Продукты', Decimal('780.00'), today - timedelta(days=1), 'cash', 'Хлеб, молоко, сыр'),
                ('Зарплата (прошлый месяц)', 'income', 'Зарплата', Decimal('82000.00'), today - timedelta(days=55), 'transfer', 'Прошлый расчётный период'),
                ('Продукты (прошлый месяц)', 'expense', 'Продукты', Decimal('14200.00'), today - timedelta(days=45), 'card', 'Суммарно за месяц'),
            ]
            for title, op_type, cat_name, amount, tx_date, method, notes in ivan_txs:
                Transaction.objects.create(
                    user=ivan,
                    category=ivan_cats[(cat_name, op_type)],
                    operation_type=op_type,
                    title=title,
                    amount=amount,
                    date=tx_date,
                    payment_method=method,
                    notes=notes,
                )

        maria_categories_spec = [
            ('Стипендия и зарплата', 'income', 'Регулярные поступления'),
            ('Подарки', 'income', 'Денежные подарки'),
            ('Кафе и рестораны', 'expense', 'Кофе, обеды, ужины'),
            ('Одежда', 'expense', 'Покупки одежды и обуви'),
            ('Образование', 'expense', 'Курсы и книги'),
        ]
        maria_cats = {}
        for name, op_type, desc in maria_categories_spec:
            cat, _ = Category.objects.get_or_create(
                user=maria,
                name=name,
                operation_type=op_type,
                defaults={'description': desc},
            )
            maria_cats[(name, op_type)] = cat

        if not Transaction.objects.filter(user=maria).exists():
            maria_txs = [
                ('Зарплата стажёра', 'income', 'Стипендия и зарплата', Decimal('45000.00'), today - timedelta(days=15), 'card', ''),
                ('Подарок на день рождения', 'income', 'Подарки', Decimal('10000.00'), today - timedelta(days=9), 'cash', 'От родителей'),
                ('Курс по Python', 'expense', 'Образование', Decimal('6500.00'), today - timedelta(days=11), 'card', 'Онлайн-обучение'),
                ('Кофе и десерт', 'expense', 'Кафе и рестораны', Decimal('480.00'), today - timedelta(days=4), 'card', 'Кофейня у дома'),
                ('Зимняя куртка', 'expense', 'Одежда', Decimal('8900.00'), today - timedelta(days=7), 'card', 'Распродажа'),
            ]
            for title, op_type, cat_name, amount, tx_date, method, notes in maria_txs:
                Transaction.objects.create(
                    user=maria,
                    category=maria_cats[(cat_name, op_type)],
                    operation_type=op_type,
                    title=title,
                    amount=amount,
                    date=tx_date,
                    payment_method=method,
                    notes=notes,
                )

        self.stdout.write(self.style.SUCCESS('База данных успешно заполнена тестовыми данными!'))
