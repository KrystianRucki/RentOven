from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .forms import OrderForm
from .models import FiringType, Order

User = get_user_model()

PASSWORD = 'Str0ng-Passw0rd!'

VALID = {
    'item_count': '6',
    'package_length_cm': '40',
    'package_width_cm': '30',
    'package_height_cm': '25',
    'notes': 'Two mugs are glazed inside only.',
}


def valid(**changes):
    """Valid form data with the seeded Bisque firing type, plus any changes."""
    return {**VALID, 'firing_type': str(FiringType.objects.get(name='Bisque').pk), **changes}


class OrderFormValidationTests(TestCase):
    def errors_for(self, **changes):
        form = OrderForm(data=valid(**changes))
        self.assertFalse(form.is_valid())
        return form.errors

    def test_valid_data_passes(self):
        self.assertTrue(OrderForm(data=valid()).is_valid())

    def test_form_has_only_customer_editable_fields(self):
        self.assertEqual(
            list(OrderForm().fields),
            ['firing_type', 'item_count', 'package_length_cm', 'package_width_cm', 'package_height_cm', 'notes'],
        )

    def test_limits_at_the_edges_are_accepted(self):
        for data in (
            {'item_count': '1', 'package_length_cm': '1', 'package_width_cm': '1', 'package_height_cm': '1'},
            {'item_count': '10', 'package_length_cm': '50', 'package_width_cm': '50', 'package_height_cm': '50'},
        ):
            with self.subTest(data=data):
                self.assertTrue(OrderForm(data=valid(**data)).is_valid())

    def test_item_count_errors(self):
        cases = {
            '': 'Enter the number of items.',
            '0': 'An order needs at least 1 item.',
            '-3': 'An order needs at least 1 item.',
            'six': 'Enter a whole number of items.',
            '2.5': 'Enter a whole number of items.',
        }
        for value, message in cases.items():
            with self.subTest(value=value):
                self.assertEqual(self.errors_for(item_count=value)['item_count'], [message])

    def test_too_many_items_asks_customer_to_contact_the_workshop(self):
        errors = self.errors_for(item_count='11')

        self.assertEqual(errors['item_count'], [
            'You can send up to 10 items in one order. '
            'For larger orders please e-mail us at wypalanie.ceramiki@rentoven.pl.',
        ])

    @override_settings(WORKSHOP_EMAIL='kiln@example.test', WORKSHOP_PHONE='+48 123 456 789')
    def test_item_limit_message_uses_configured_contact_and_phone(self):
        message = self.errors_for(item_count='25')['item_count'][0]

        self.assertIn('e-mail us at kiln@example.test or call +48 123 456 789', message)

    def test_every_package_side_is_validated(self):
        for name, side in (('package_length_cm', 'length'), ('package_width_cm', 'width'), ('package_height_cm', 'height')):
            cases = {
                '': f'Enter the package {side} in cm.',
                '0': f'The package {side} must be at least 1 cm.',
                '-1': f'The package {side} must be at least 1 cm.',
                '51': f'The package {side} can be at most 50 cm.',
                '40.5': f'Enter the package {side} as a whole number of cm.',
                'big': f'Enter the package {side} as a whole number of cm.',
            }
            for value, message in cases.items():
                with self.subTest(field=name, value=value):
                    self.assertEqual(self.errors_for(**{name: value})[name], [message])

    def test_notes_are_optional_and_trimmed(self):
        for notes, expected in (('', ''), ('   ', ''), ('  Handle with care  ', 'Handle with care')):
            with self.subTest(notes=notes):
                form = OrderForm(data=valid(notes=notes))
                self.assertTrue(form.is_valid())
                self.assertEqual(form.cleaned_data['notes'], expected)

    def test_notes_over_1000_characters_are_rejected(self):
        self.assertTrue(OrderForm(data=valid(notes='x' * 1000)).is_valid())

        errors = self.errors_for(notes='x' * 1001)

        self.assertEqual(errors['notes'], ['Notes can be at most 1000 characters (you entered 1001).'])


class OrderCreateViewTests(TestCase):
    url = reverse('orders:create')

    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        cls.bob = User.objects.create_user(email='bob@example.com', first_name='Bob', password=PASSWORD)

    def login_url(self):
        return f"{reverse('accounts:login')}?next={self.url}"

    def test_anonymous_visitor_is_sent_to_login(self):
        self.assertRedirects(self.client.get(self.url), self.login_url())

    def test_anonymous_post_creates_nothing(self):
        response = self.client.post(self.url, valid())

        self.assertRedirects(response, self.login_url())
        self.assertFalse(Order.objects.exists())

    def test_signed_in_customer_sees_the_form(self):
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.context['form'], OrderForm)
        self.assertContains(response, 'name="package_height_cm"')

    def test_valid_order_is_saved_for_current_customer_as_new(self):
        self.client.force_login(self.anna)

        response = self.client.post(self.url, valid())

        order = Order.objects.get()
        self.assertRedirects(response, reverse('orders:detail', args=[order.pk]))
        self.assertEqual(order.customer, self.anna)
        self.assertEqual(order.status, Order.Status.NEW)
        self.assertEqual(
            (order.item_count, order.package_length_cm, order.package_width_cm, order.package_height_cm),
            (6, 40, 30, 25),
        )
        self.assertEqual(order.notes, 'Two mugs are glazed inside only.')

    def test_order_page_confirms_the_order_once(self):
        self.client.force_login(self.anna)

        response = self.client.post(self.url, valid(), follow=True)

        self.assertContains(response, 'Order received.')
        self.assertContains(response, 'New')
        self.assertNotContains(self.client.get(response.redirect_chain[-1][0]), 'Order received.')

    def test_submitted_customer_status_and_number_are_ignored(self):
        self.client.force_login(self.anna)

        self.client.post(self.url, {
            **valid(), 'customer': self.bob.pk, 'status': 'COLLECTED', 'number': 'RO-HACKED',
        })

        order = Order.objects.get()
        self.assertEqual(order.customer, self.anna)
        self.assertEqual(order.status, Order.Status.NEW)
        self.assertNotEqual(order.number, 'RO-HACKED')
        self.assertRegex(order.number, r'^RO-\d{4}-\d{4}$')

    def test_invalid_order_shows_errors_and_keeps_values(self):
        self.client.force_login(self.anna)

        response = self.client.post(self.url, valid(item_count='12', package_width_cm=''))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())
        self.assertContains(response, 'You can send up to 10 items in one order.')
        self.assertContains(response, 'Enter the package width in cm.')
        self.assertContains(response, 'value="40"')
        self.assertContains(response, 'aria-invalid="true"')

    def test_csrf_token_is_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.anna)

        response = client.post(self.url, valid())

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Order.objects.exists())


class OrderDetailViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        cls.bob = User.objects.create_user(email='bob@example.com', first_name='Bob', password=PASSWORD)
        cls.order = Order.objects.create(
            customer=cls.anna, firing_type=FiringType.objects.get(name='Glaze'), item_count=6, package_length_cm=40, package_width_cm=30, package_height_cm=25,
            notes='<b>fragile</b>',
        )
        cls.url = reverse('orders:detail', args=[cls.order.pk])

    def test_owner_sees_order_details_and_status(self):
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['order'], self.order)
        self.assertContains(response, 'New')
        self.assertContains(response, '40 × 30 × 25 cm')

    def test_notes_are_escaped(self):
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertNotContains(response, '<b>fragile</b>')
        self.assertContains(response, '&lt;b&gt;fragile&lt;/b&gt;')

    def test_status_change_is_visible_to_the_customer(self):
        self.order.status = Order.Status.FIRING
        self.order.save()
        self.client.force_login(self.anna)

        self.assertContains(self.client.get(self.url), 'Firing')

    def test_other_customer_gets_404(self):
        self.client.force_login(self.bob)

        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_missing_order_gets_404(self):
        self.client.force_login(self.anna)

        self.assertEqual(self.client.get(reverse('orders:detail', args=[999999])).status_code, 404)

    def test_anonymous_visitor_is_sent_to_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, f"{reverse('accounts:login')}?next={self.url}")
