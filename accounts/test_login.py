from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import Client, TestCase
from django.urls import reverse

User = get_user_model()

PASSWORD = 'Str0ng-Passw0rd!'


class LoginTests(TestCase):
    url = reverse('accounts:login')

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)

    def login(self, email='anna@example.com', password=PASSWORD, **extra):
        return self.client.post(self.url, {'username': email, 'password': password, **extra})

    def assert_logged_in(self):
        self.assertEqual(self.client.session.get(SESSION_KEY), str(self.user.pk))

    def assert_logged_out(self):
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_login_page_has_email_and_password_fields(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['form'].fields), ['username', 'password'])
        self.assertEqual(response.context['form'].fields['username'].label, 'Email address')

    def test_login_page_uses_shared_field_markup(self):
        response = self.client.get(self.url)

        self.assertTemplateUsed(response, 'includes/form_fields.html')
        self.assertContains(response, 'class="field__label" for="id_username"')
        self.assertContains(response, 'js/password-toggle.js')

    def test_invalid_login_error_is_shown_in_alert(self):
        response = self.login(password='wrong-password')

        self.assertContains(response, '<div class="alert alert--error" role="alert">')

    def test_valid_credentials_log_in_and_redirect_to_panel(self):
        response = self.login()

        self.assertRedirects(response, reverse('panel'))
        self.assert_logged_in()

    def test_email_is_case_insensitive(self):
        self.login(email='ANNA@Example.com')

        self.assert_logged_in()

    def test_wrong_password_is_rejected(self):
        response = self.login(password='wrong-password')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Incorrect e-mail address or password.')
        self.assert_logged_out()

    def test_unknown_email_is_rejected_with_same_message(self):
        response = self.login(email='nobody@example.com')

        self.assertContains(response, 'Incorrect e-mail address or password.')
        self.assert_logged_out()

    def test_empty_form_is_rejected(self):
        response = self.login(email='', password='')

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors)
        self.assert_logged_out()

    def test_inactive_user_cannot_log_in(self):
        self.user.is_active = False
        self.user.save()

        response = self.login()

        self.assertEqual(response.status_code, 200)
        self.assert_logged_out()

    def test_session_key_is_rotated_on_login(self):
        self.client.get(self.url)
        self.client.session.save()
        before = self.client.session.session_key

        self.login()

        self.assertNotEqual(self.client.session.session_key, before)

    def test_safe_next_url_is_followed(self):
        response = self.login(next='/accounts/register/')

        self.assertRedirects(response, '/accounts/register/')

    def test_external_next_url_is_ignored(self):
        response = self.login(next='https://evil.example.com/')

        self.assertRedirects(response, reverse('panel'))

    def test_signed_in_user_is_redirected_away_from_login_page(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertRedirects(response, reverse('panel'))

    def test_csrf_token_is_required(self):
        client = Client(enforce_csrf_checks=True)

        response = client.post(self.url, {'username': 'anna@example.com', 'password': PASSWORD})

        self.assertEqual(response.status_code, 403)


class LogoutTests(TestCase):
    url = reverse('accounts:logout')

    def setUp(self):
        self.user = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        self.client.force_login(self.user)

    def test_logout_ends_session_and_redirects_to_login(self):
        response = self.client.post(self.url)

        self.assertRedirects(response, reverse('accounts:login'))
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_logout_requires_post(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertIn(SESSION_KEY, self.client.session)


class HomePageTests(TestCase):
    def test_anonymous_visitor_sees_sign_in_and_register_links(self):
        response = self.client.get(reverse('home'))

        self.assertContains(response, reverse('accounts:login'))
        self.assertContains(response, reverse('accounts:register'))

    def test_signed_in_user_is_greeted_and_can_sign_out(self):
        user = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        self.client.force_login(user)

        response = self.client.get(reverse('home'))

        self.assertContains(response, 'Hello, Anna')
        self.assertContains(response, 'anna@example.com')
        self.assertContains(response, f'action="{reverse("accounts:logout")}"')
