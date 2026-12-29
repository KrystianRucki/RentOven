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

        # session + user + tab counts + page count + orders with their firing types
        with self.assertNumQueries(5):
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
        self.assertContains(first, 'href="?show=active&amp;page=2"')
        self.assertEqual(list(second.context['orders']), orders[10:])
        self.assertEqual(self.client.get(self.url, {'page': 3}).status_code, 404)

    def test_anonymous_visitor_is_sent_to_login(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('accounts:login')}?next={self.url}")


class OrderListTabTests(TestCase):
    url = reverse('panel')

    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        cls.bob = User.objects.create_user(email='bob@example.com', first_name='Bob', password=PASSWORD)

    def setUp(self):
        self.client.force_login(self.anna)

    def order(self, customer, status):
        return Order.objects.create(
            customer=customer, firing_type=FiringType.objects.get(name='Bisque'), status=status, item_count=1,
            package_length_cm=10, package_width_cm=10, package_height_cm=10,
        )

    def statuses(self, **query):
        return {order.status for order in self.client.get(self.url, query).context['orders']}

    def test_each_tab_shows_matching_statuses(self):
        for status in Order.Status.values:
            self.order(self.anna, status)
        active = {'NEW', 'ACCEPTED', 'FIRING', 'READY_FOR_PICKUP'}

        self.assertEqual(self.statuses(show='active'), active)
        self.assertEqual(self.statuses(show='completed'), {'COLLECTED'})
        self.assertEqual(self.statuses(show='all'), active | {'COLLECTED'})

    def test_active_is_the_default_also_for_unknown_values(self):
        self.order(self.anna, 'NEW')
        self.order(self.anna, 'COLLECTED')

        self.assertEqual(self.statuses(), {'NEW'})
        self.assertEqual(self.statuses(show='hacked'), {'NEW'})

    def test_counts_cover_only_own_orders_and_current_tab_is_marked(self):
        self.order(self.anna, 'NEW')
        self.order(self.anna, 'FIRING')
        self.order(self.anna, 'COLLECTED')
        self.order(self.bob, 'COLLECTED')

        response = self.client.get(self.url, {'show': 'completed'})

        self.assertEqual(
            {tab['key']: tab['count'] for tab in response.context['tabs']},
            {'active': 2, 'completed': 1, 'all': 3},
        )
        self.assertContains(response, 'href="?show=completed" aria-current="page"')
        self.assertNotContains(response, 'href="?show=active" aria-current="page"')

    def test_other_customers_orders_stay_hidden_in_every_tab(self):
        self.order(self.anna, 'NEW')
        self.order(self.anna, 'COLLECTED')
        for status in Order.Status.values:
            self.order(self.bob, status)

        for tab in ('active', 'completed', 'all'):
            with self.subTest(tab=tab):
                orders = self.client.get(self.url, {'show': tab}).context['orders']
                self.assertEqual({order.customer_id for order in orders}, {self.anna.pk})

    def test_empty_tabs_have_their_own_message(self):
        order = self.order(self.anna, 'NEW')
        self.assertContains(self.client.get(self.url, {'show': 'completed'}), 'No completed orders yet.')

        Order.objects.filter(pk=order.pk).update(status='COLLECTED')
        self.assertContains(self.client.get(self.url), 'No active orders right now.')

    def test_tabs_are_hidden_until_the_first_order(self):
        self.assertNotContains(self.client.get(self.url), 'class="tabs"')

    def test_paging_stays_in_the_current_tab(self):
        for _ in range(11):
            self.order(self.anna, 'COLLECTED')
        self.order(self.anna, 'NEW')

        first = self.client.get(self.url, {'show': 'completed'})
        second = self.client.get(self.url, {'show': 'completed', 'page': 2})

        self.assertContains(first, 'href="?show=completed&amp;page=2"')
        self.assertContains(second, 'href="?show=completed&amp;page=1"')
        self.assertEqual([order.status for order in second.context['orders']], ['COLLECTED'])
