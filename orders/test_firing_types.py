from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from .forms import OrderForm
from .labels import build_label
from .models import FiringType, Order
from .test_labels import pdf_text
from .test_views import valid

User = get_user_model()

PASSWORD = 'Str0ng-Passw0rd!'


def make_order(customer, firing_type):
    return Order.objects.create(
        customer=customer, firing_type=firing_type, item_count=2,
        package_length_cm=30, package_width_cm=20, package_height_cm=15,
    )


class FiringTypeModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.bisque = FiringType.objects.get(name='Bisque')
        cls.glaze = FiringType.objects.get(name='Glaze')

    def test_workshop_types_are_added_by_migration_and_sorted_by_temperature(self):
        self.assertEqual(
            list(FiringType.objects.values_list('name', 'temperature_c')),
            [('Bisque', 1000), ('Glaze', 1300)],
        )

    def test_string_shows_name_and_temperature(self):
        self.assertEqual(str(self.glaze), 'Glaze (1300 °C)')

    def test_temperature_must_be_within_kiln_range(self):
        for temperature in (99, 1401):
            with self.subTest(temperature=temperature):
                with self.assertRaises(ValidationError) as caught:
                    FiringType(name='Test', temperature_c=temperature).full_clean()
                self.assertIn('temperature_c', caught.exception.message_dict)
        FiringType(name='Test', temperature_c=100).full_clean()
        FiringType(name='Test', temperature_c=1400).full_clean()

    def test_database_rejects_temperature_outside_range(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            FiringType.objects.create(name='Too hot', temperature_c=2000)

    def test_name_is_unique(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            FiringType.objects.create(name='Glaze', temperature_c=1250)

    def test_type_used_by_an_order_cannot_be_deleted(self):
        customer = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        make_order(customer, self.glaze)

        with self.assertRaises(ProtectedError):
            self.glaze.delete()

    def test_order_needs_a_firing_type(self):
        customer = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        order = Order(customer=customer, item_count=1, package_length_cm=10, package_width_cm=10, package_height_cm=10)

        with self.assertRaises(ValidationError) as caught:
            order.full_clean()
        self.assertIn('firing_type', caught.exception.message_dict)


class FiringTypeFormTests(TestCase):
    def test_firing_type_is_required(self):
        form = OrderForm(data=valid(firing_type=''))

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors['firing_type'], ['Choose a firing type.'])

    def test_unknown_firing_type_is_rejected(self):
        for value in ('999999', 'glaze', '-1'):
            with self.subTest(value=value):
                form = OrderForm(data=valid(firing_type=value))
                self.assertFalse(form.is_valid())
                self.assertEqual(form.errors['firing_type'], ['Choose one of the firing types listed.'])

    def test_choices_come_from_the_table(self):
        FiringType.objects.create(name='Raku', temperature_c=950)

        names = [choice.instance.name for choice, _ in OrderForm().fields['firing_type'].choices]

        self.assertEqual(names, ['Raku', 'Bisque', 'Glaze'])


class FiringTypeOrderFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        cls.glaze = FiringType.objects.get(name='Glaze')

    def setUp(self):
        self.client.force_login(self.anna)

    def test_form_page_lists_firing_types_with_temperatures(self):
        response = self.client.get(reverse('orders:create'))

        self.assertContains(response, 'type="radio" name="firing_type"', count=2)
        self.assertContains(response, '<span class="choice__name">Bisque</span>', html=True)
        self.assertContains(response, '<span class="choice__detail">1300 °C</span>', html=True)

    def test_chosen_firing_type_is_saved(self):
        self.client.post(reverse('orders:create'), valid(firing_type=str(self.glaze.pk)))

        self.assertEqual(Order.objects.get(customer=self.anna).firing_type, self.glaze)

    def test_missing_firing_type_shows_error_and_saves_nothing(self):
        response = self.client.post(reverse('orders:create'), valid(firing_type=''))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Choose a firing type.')
        self.assertFalse(Order.objects.exists())

    def test_order_page_and_label_show_the_firing_type(self):
        order = make_order(self.anna, self.glaze)

        response = self.client.get(reverse('orders:detail', args=[order.pk]))

        self.assertContains(response, '<dt>Firing type</dt>')
        self.assertContains(response, '<dd>Glaze (1300 °C)</dd>', html=True)
        self.assertIn('Firing: Glaze, 1300 °C', pdf_text(build_label(order).getvalue())[1])


class FiringTypeMigrationTests(TransactionTestCase):
    """Migrations 0005-0007 add the firing types and give orders placed before them Bisque."""

    serialized_rollback = True

    before = [('orders', '0004_order_number_required')]
    after = [('orders', '0007_order_firing_type_required')]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        self.migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())

    def test_existing_orders_get_bisque(self):
        old_apps = self.migrate(self.before)
        OldUser = old_apps.get_model('accounts', 'User')
        OldOrder = old_apps.get_model('orders', 'Order')
        anna = OldUser.objects.create(email='anna@example.com', first_name='Anna', password='!')
        order = OldOrder.objects.create(
            number='RO-2026-0001', customer=anna, item_count=1,
            package_length_cm=10, package_width_cm=10, package_height_cm=10,
        )

        new_apps = self.migrate(self.after)

        NewOrder = new_apps.get_model('orders', 'Order')
        migrated = NewOrder.objects.select_related('firing_type').get(pk=order.pk)
        self.assertEqual((migrated.firing_type.name, migrated.firing_type.temperature_c), ('Bisque', 1000))
