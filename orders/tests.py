from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from .models import Order, OrderStatus

User = get_user_model()


def make_order(customer, **overrides):
    data = {
        'customer': customer,
        'item_count': 6,
        'package_length_cm': 40,
        'package_width_cm': 30,
        'package_height_cm': 25,
        'notes': 'Two mugs are glazed inside only.',
    }
    data.update(overrides)
    return Order.objects.create(**data)


class OrderModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password='Str0ng-Passw0rd!')
        cls.bob = User.objects.create_user(email='bob@example.com', first_name='Bob', password='Str0ng-Passw0rd!')

    def test_new_order_starts_as_new_and_is_timestamped(self):
        order = make_order(self.anna)

        self.assertEqual(order.status, Order.Status.NEW)
        self.assertIsNotNone(order.created_at)
        self.assertIsNotNone(order.updated_at)

    def test_statuses_follow_the_ro10_workflow(self):
        self.assertEqual(
            OrderStatus.values,
            ['NEW', 'ACCEPTED', 'FIRING', 'READY_FOR_PICKUP', 'COLLECTED'],
        )
        self.assertEqual(Order.Status.READY_FOR_PICKUP.label, 'Ready for pickup')

    def test_order_belongs_to_its_customer(self):
        mine = make_order(self.anna)
        make_order(self.bob)

        self.assertEqual(list(self.anna.orders.all()), [mine])
        self.assertEqual(mine.customer, self.anna)

    def test_status_can_be_changed_and_saved(self):
        order = make_order(self.anna)

        order.status = Order.Status.FIRING
        order.save()

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.FIRING)
        self.assertEqual(order.get_status_display(), 'Firing')

    def test_newest_orders_come_first(self):
        first = make_order(self.anna)
        second = make_order(self.anna)

        self.assertEqual(list(Order.objects.all()), [second, first])

    def test_notes_are_optional(self):
        order = make_order(self.anna, notes='')

        order.full_clean()

    def test_package_dimensions_text(self):
        order = make_order(self.anna)

        self.assertEqual(order.package_dimensions, '40 × 30 × 25 cm')

    def test_string_is_number_or_fallback(self):
        order = make_order(self.anna)
        self.assertEqual(str(order), f'Order #{order.pk}')

        order.number = 'RO-2026-0001'
        self.assertEqual(str(order), 'RO-2026-0001')

    def test_order_number_is_unique(self):
        make_order(self.anna, number='RO-2026-0001')

        with self.assertRaises(IntegrityError), transaction.atomic():
            make_order(self.bob, number='RO-2026-0001')

    def test_orders_without_number_yet_do_not_clash(self):
        make_order(self.anna)
        make_order(self.anna)

        self.assertEqual(Order.objects.filter(number__isnull=True).count(), 2)

    def test_customer_with_orders_cannot_be_deleted(self):
        make_order(self.anna)

        with self.assertRaises(ProtectedError):
            self.anna.delete()


class OrderValidationTests(TestCase):
    """Range checks in Django validation (forms) and in the database itself."""

    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password='Str0ng-Passw0rd!')

    def build(self, **overrides):
        data = {
            'customer': self.anna, 'item_count': 3,
            'package_length_cm': 30, 'package_width_cm': 20, 'package_height_cm': 15,
        }
        data.update(overrides)
        return Order(**data)

    def test_valid_order_passes_validation(self):
        self.build().full_clean()

    def test_item_count_and_sizes_outside_range_are_invalid(self):
        cases = {
            'item_count': [0, 101],
            'package_length_cm': [0, 201],
            'package_width_cm': [0, 201],
            'package_height_cm': [0, 201],
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValidationError) as ctx:
                        self.build(**{field: value}).full_clean()
                    self.assertIn(field, ctx.exception.message_dict)

    def test_unknown_status_is_invalid(self):
        with self.assertRaises(ValidationError) as ctx:
            self.build(status='LOST').full_clean()

        self.assertIn('status', ctx.exception.message_dict)

    def test_notes_longer_than_1000_characters_are_invalid(self):
        with self.assertRaises(ValidationError) as ctx:
            self.build(notes='x' * 1001).full_clean()

        self.assertIn('notes', ctx.exception.message_dict)

    def test_database_rejects_unknown_status(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.build(status='LOST').save()

    def test_database_rejects_out_of_range_values(self):
        for field, value in [('item_count', 0), ('item_count', 101), ('package_height_cm', 0), ('package_width_cm', 201)]:
            with self.subTest(field=field, value=value):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    self.build(**{field: value}).save()


class OrderAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(email='admin@example.com', first_name='Admin', password='Str0ng-Passw0rd!')
        customer = User.objects.create_user(email='anna@example.com', first_name='Anna', password='Str0ng-Passw0rd!')
        cls.order = make_order(customer)

    def test_order_is_registered_in_admin(self):
        self.assertIn(Order, site._registry)

    def test_admin_list_and_change_pages_load(self):
        self.client.force_login(self.admin)

        changelist = self.client.get(reverse('admin:orders_order_changelist'))
        change = self.client.get(reverse('admin:orders_order_change', args=[self.order.pk]))

        self.assertContains(changelist, 'anna@example.com')
        self.assertContains(changelist, '40 × 30 × 25 cm')
        self.assertEqual(change.status_code, 200)
