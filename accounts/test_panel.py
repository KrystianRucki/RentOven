from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

PASSWORD = 'Str0ng-Passw0rd!'


class PanelAccessTests(TestCase):
    url = reverse('panel')

    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        cls.bob = User.objects.create_user(email='bob@example.com', first_name='Bob', password=PASSWORD)

    def test_anonymous_visitor_is_sent_to_login_with_next(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, f"{reverse('accounts:login')}?next={self.url}")

    def test_login_from_redirect_returns_to_panel(self):
        login_url = self.client.get(self.url).url

        response = self.client.post(login_url, {
            'username': 'anna@example.com', 'password': PASSWORD, 'next': self.url,
        })

        self.assertRedirects(response, self.url)

    def test_signed_in_customer_sees_own_panel(self):
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'orders/order_list.html')
        self.assertContains(response, 'Hello, Anna')
        self.assertContains(response, 'anna@example.com')
        self.assertNotContains(response, 'bob@example.com')

    def test_panel_shows_empty_orders_state_and_sign_out(self):
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertContains(response, 'You have no orders yet.')
        self.assertContains(response, f'action="{reverse("accounts:logout")}"')

    def test_panel_is_closed_again_after_sign_out(self):
        self.client.force_login(self.anna)
        self.client.post(reverse('accounts:logout'))

        response = self.client.get(self.url)

        self.assertRedirects(response, f"{reverse('accounts:login')}?next={self.url}")

    def test_inactive_user_session_does_not_open_panel(self):
        self.client.force_login(self.anna)
        User.objects.filter(pk=self.anna.pk).update(is_active=False)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)

    def test_password_change_ends_other_sessions(self):
        self.client.force_login(self.anna)
        self.anna.set_password('An0ther-Passw0rd!')
        self.anna.save()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)


class SignedInRedirectTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)

    def test_signed_in_user_is_redirected_from_registration_to_panel(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('accounts:register'))

        self.assertRedirects(response, reverse('panel'))

    def test_signed_in_user_cannot_post_registration(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse('accounts:register'), {
            'first_name': 'Eve', 'email': 'eve@example.com',
            'password1': PASSWORD, 'password2': PASSWORD,
        })

        self.assertRedirects(response, reverse('panel'))
        self.assertFalse(User.objects.filter(email='eve@example.com').exists())
