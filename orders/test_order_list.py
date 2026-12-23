import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import FiringType, Order

User = get_user_model()

PASSWORD = 'Str0ng-Passw0rd!'


class CustomerOrderListTests(TestCase):
    url = reverse('panel')

    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        cls.bob = User.objects.create_user(email='bob@example.com', first_name='Bob', password=PASSWORD)
        cls.bisque = FiringType.objects.get(name='Bisque')
        cls.glaze = FiringType.objects.get(name='Glaze')

    def order(self, customer, days_ago=0, **extra):
        data = {
            'customer': customer, 'firing_type': self.bisque, 'item_count': 2,
            'package_length_cm': 30, 'package_width_cm': 20, 'package_height_cm': 15,
        }
        data.update(extra)
        order = Order.objects.create(**data)
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - datetime.timedelta(days=days_ago))
        order.refresh_from_db()
        return order

    def test_list_contains_only_the_customers_own_orders(self):
        mine = [self.order(self.anna), self.order(self.anna)]
        theirs = self.order(self.bob)
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertEqual({o.pk for o in response.context['orders']}, {o.pk for o in mine})
        self.assertNotContains(response, theirs.number)
        self.assertNotContains(response, theirs.get_absolute_url())

    def test_newest_order_comes_first(self):
        old = self.order(self.anna, days_ago=5)
        new = self.order(self.anna, days_ago=0)
        middle = self.order(self.anna, days_ago=2)
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertEqual(list(response.context['orders']), [new, middle, old])

    def test_each_row_shows_details_status_and_links_to_the_order(self):
        order = self.order(self.anna, firing_type=self.glaze, item_count=1, status=Order.Status.FIRING)
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertContains(response, f'href="{order.get_absolute_url()}"')
        self.assertContains(response, order.number)
        self.assertContains(response, 'Glaze · 1 item · 30 × 20 × 15 cm')
        self.assertContains(response, '<span class="status status--firing">Firing</span>', html=True)

    def test_orders_and_firing_types_are_read_in_one_query(self):
        for _ in range(5):
            self.order(self.anna)
        self.client.force_login(self.anna)

        # session + user + page count + orders with their firing types
        with self.assertNumQueries(4):
            self.client.get(self.url)

    def test_create_order_button_is_above_the_list(self):
        self.order(self.anna)
        self.client.force_login(self.anna)

        content = self.client.get(self.url).content.decode()

        button = content.index(f'<a class="button" href="{reverse("orders:create")}">Create order</a>')
        self.assertLess(button, content.index('class="order-list"'))

    def test_empty_list_invites_the_first_order(self):
        self.order(self.bob)
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertContains(response, 'You have no orders yet.')
        self.assertContains(response, 'Place your first firing order')
        self.assertNotContains(response, 'class="order-list"')

    def test_long_lists_are_split_into_pages_of_ten(self):
        orders = [self.order(self.anna, days_ago=day) for day in range(12)]
        self.client.force_login(self.anna)

        first = self.client.get(self.url)
        second = self.client.get(self.url, {'page': 2})

        self.assertEqual(list(first.context['orders']), orders[:10])
        self.assertContains(first, 'Page 1 of 2')
        self.assertContains(first, 'href="?page=2"')
        self.assertEqual(list(second.context['orders']), orders[10:])
        self.assertEqual(self.client.get(self.url, {'page': 3}).status_code, 404)

    def test_anonymous_visitor_is_sent_to_login(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('accounts:login')}?next={self.url}")
