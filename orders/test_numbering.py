import datetime
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from .models import FiringType, Order, next_order_number

User = get_user_model()


def on(year):
    """Pretend today is a day in the given year."""
    return mock.patch('orders.models.timezone.localdate', return_value=datetime.date(year, 6, 1))


class OrderNumberTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password='Str0ng-Passw0rd!')
        cls.bob = User.objects.create_user(email='bob@example.com', first_name='Bob', password='Str0ng-Passw0rd!')

    def order(self, customer=None, **extra):
        data = {
            'customer': customer or self.anna, 'firing_type': FiringType.objects.get(name='Bisque'),
            'item_count': 2,
            'package_length_cm': 30, 'package_width_cm': 20, 'package_height_cm': 15,
        }
        data.update(extra)
        return Order.objects.create(**data)

    def test_orders_are_numbered_in_sequence_across_customers(self):
        with on(2026):
            numbers = [self.order().number, self.order(self.bob).number, self.order().number]

        self.assertEqual(numbers, ['RO-2026-0001', 'RO-2026-0002', 'RO-2026-0003'])

    def test_numbering_starts_again_each_year(self):
        with on(2026):
            self.order()
            self.order()
        with on(2027):
            first_of_2027 = self.order()

        self.assertEqual(first_of_2027.number, 'RO-2027-0001')

    def test_numbering_continues_after_the_highest_number(self):
        self.order(number='RO-2026-0041')

        with on(2026):
            self.assertEqual(self.order().number, 'RO-2026-0042')

    def test_more_than_9999_orders_keep_counting(self):
        self.order(number='RO-2026-9999')

        with on(2026):
            self.assertEqual(self.order().number, 'RO-2026-10000')
            self.assertEqual(self.order().number, 'RO-2026-10001')

    def test_number_does_not_change_when_order_is_saved_again(self):
        order = self.order()
        number = order.number

        order.status = Order.Status.FIRING
        order.save()
        order.refresh_from_db()

        self.assertEqual(order.number, number)

    def test_taken_number_is_retried_with_the_next_one(self):
        self.order(number='RO-2026-0001')

        # Simulates another order grabbing the same number at the same moment.
        with mock.patch('orders.models.next_order_number', side_effect=['RO-2026-0001', 'RO-2026-0002']):
            order = self.order()

        self.assertEqual(order.number, 'RO-2026-0002')

    def test_other_database_errors_are_not_retried(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.order(item_count=0)

        self.assertEqual(Order.objects.count(), 0)

    def test_next_order_number_on_empty_year(self):
        self.assertEqual(next_order_number(Order.objects.all(), 2030), 'RO-2030-0001')


class NumberExistingOrdersMigrationTests(TransactionTestCase):
    """Migrations 0003/0004 number orders saved before numbering existed, then make the number required."""

    # Migrating back and forth empties the tables; this restores the seeded firing types afterwards.
    serialized_rollback = True

    before = [('orders', '0002_lower_item_and_package_limits')]
    after = [('orders', '0004_order_number_required')]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        self.migrate(executor_leaf_nodes())

    def test_existing_orders_are_numbered_by_creation_year_and_time(self):
        old_apps = self.migrate(self.before)
        OldUser = old_apps.get_model('accounts', 'User')
        OldOrder = old_apps.get_model('orders', 'Order')
        anna = OldUser.objects.create(email='anna@example.com', first_name='Anna', password='!')
        moments = {
            'march_2026': datetime.datetime(2026, 3, 1, 10),
            'new_year_eve_2025': datetime.datetime(2025, 12, 31, 23),
            'january_2026': datetime.datetime(2026, 1, 5, 9),
        }
        ids = {}
        for name, moment in moments.items():
            order = OldOrder.objects.create(
                customer=anna, item_count=1, package_length_cm=10, package_width_cm=10, package_height_cm=10,
            )
            OldOrder.objects.filter(pk=order.pk).update(created_at=timezone.make_aware(moment))
            ids[name] = order.pk
        self.assertEqual(OldOrder.objects.filter(number__isnull=True).count(), 3)

        new_apps = self.migrate(self.after)
        NewOrder = new_apps.get_model('orders', 'Order')

        numbers = {name: NewOrder.objects.get(pk=pk).number for name, pk in ids.items()}
        self.assertEqual(numbers, {
            'new_year_eve_2025': 'RO-2025-0001',
            'january_2026': 'RO-2026-0001',
            'march_2026': 'RO-2026-0002',
        })


def executor_leaf_nodes():
    return MigrationExecutor(connection).loader.graph.leaf_nodes()
