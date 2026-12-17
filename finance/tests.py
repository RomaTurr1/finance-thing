from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Category, Transaction


class FinanceAppTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username='user1', password='Password123!')
        self.user2 = User.objects.create_user(username='user2', password='Password123!')

        self.cat_exp = Category.objects.create(
            user=self.user1, name='Продукты', operation_type='expense'
        )
        self.cat_inc = Category.objects.create(
            user=self.user1, name='Зарплата', operation_type='income'
        )
        self.cat_user2 = Category.objects.create(
            user=self.user2, name='Кафе', operation_type='expense'
        )

        self.tx1 = Transaction.objects.create(
            user=self.user1,
            category=self.cat_exp,
            operation_type='expense',
            title='Покупка хлеба',
            amount=Decimal('150.00'),
            date=date(2026, 12, 10),
        )
        self.tx2 = Transaction.objects.create(
            user=self.user1,
            category=self.cat_inc,
            operation_type='income',
            title='Зарплата',
            amount=Decimal('50000.00'),
            date=date(2026, 12, 5),
        )
        self.tx_user2 = Transaction.objects.create(
            user=self.user2,
            category=self.cat_user2,
            operation_type='expense',
            title='Кофе',
            amount=Decimal('300.00'),
            date=date(2026, 12, 11),
        )

    def test_guest_redirected_from_protected_pages(self):
        for name in ('transaction_list', 'category_list', 'statistics', 'profile'):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 302)
            self.assertIn('/login/', resp.url)

    def test_negative_amount_validation(self):
        self.client.login(username='user1', password='Password123!')
        resp = self.client.post(
            reverse('transaction_create'),
            {
                'operation_type': 'expense',
                'category': self.cat_exp.pk,
                'title': 'Тест',
                'amount': '-100.00',
                'date': '2026-12-15',
                'payment_method': 'card',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Сумма операции должна быть положительной')

    def test_category_operation_type_mismatch_validation(self):
        self.client.login(username='user1', password='Password123!')
        resp = self.client.post(
            reverse('transaction_create'),
            {
                'operation_type': 'income',
                'category': self.cat_exp.pk,
                'title': 'Неверный тип',
                'amount': '500.00',
                'date': '2026-12-15',
                'payment_method': 'card',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'предназначена для типа')

    def test_cannot_access_other_users_transaction(self):
        self.client.login(username='user1', password='Password123!')
        for name in ('transaction_detail', 'transaction_update', 'transaction_delete'):
            resp = self.client.get(reverse(name, args=[self.tx_user2.pk]))
            self.assertEqual(resp.status_code, 404)

    def test_search_filter_and_sort(self):
        self.client.login(username='user1', password='Password123!')
        resp = self.client.get(
            reverse('transaction_list'),
            {'q': 'хлеба', 'operation_type': 'expense', 'sort': '-amount'},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Покупка хлеба')
        self.assertNotContains(resp, '50000.00')

        resp_empty = self.client.get(reverse('transaction_list'), {'q': 'несуществующее'})
        self.assertContains(resp_empty, 'Совпадений не найдено')

    def test_statistics_page(self):
        self.client.login(username='user1', password='Password123!')
        resp = self.client.get(reverse('statistics'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '50000,00')
        self.assertContains(resp, '150,00')
