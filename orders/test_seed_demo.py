from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .management.commands.seed_demo import DEMO_EMAIL, DEMO_ORDERS, DEMO_PASSWORD
from .models import FiringType, Order

User = get_user_model()


def seed():
    call_command('seed_demo', stdout=StringIO())


# Tests always run with DEBUG off, which the command refuses.
@override_settings(DEBUG=True)
class SeedDemoTests(TestCase):
    def test_demo_customer_can_sign_in_and_has_orders_in_every_status(self):
        seed()

        response = self.client.post(reverse('accounts:login'), {'username': DEMO_EMAIL, 'password': DEMO_PASSWORD})

        self.assertRedirects(response, reverse('panel'))
        self.assertEqual(set(Order.objects.values_list('status', flat=True)), set(Order.Status.values))
        user = User.objects.get()
        self.assertFalse(user.is_staff or user.is_superuser)

    def test_sample_orders_are_valid_and_numbered_by_date(self):
        seed()

        orders = list(Order.objects.order_by('created_at'))
        for order in orders:
            order.full_clean()
        numbers = [order.number for order in orders]
        self.assertEqual(numbers, sorted(numbers))

    def test_running_again_starts_over_but_keeps_other_customers(self):
        anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=DEMO_PASSWORD)
        theirs = Order.objects.create(
            customer=anna, firing_type=FiringType.objects.get(name='Bisque'), item_count=1,
            package_length_cm=10, package_width_cm=10, package_height_cm=10,
        )

        seed()
        seed()

        self.assertEqual(Order.objects.filter(customer__email=DEMO_EMAIL).count(), len(DEMO_ORDERS))
        self.assertTrue(Order.objects.filter(pk=theirs.pk).exists())

    @override_settings(DEBUG=False)
    def test_refuses_to_run_without_debug(self):
        with self.assertRaises(CommandError):
            seed()

        self.assertFalse(User.objects.exists())
