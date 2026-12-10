from django.contrib.auth import SESSION_KEY, authenticate, get_user_model
from django.test import Client, TestCase
from django.urls import reverse

User = get_user_model()

PASSWORD = 'Str0ng-Passw0rd!'


class RegistrationTests(TestCase):
    url = reverse('accounts:register')

    def data(self, **overrides):
        return {
            'first_name': 'Anna',
            'email': 'anna@example.com',
            'password1': PASSWORD,
            'password2': PASSWORD,
            **overrides,
        }

    def assert_rejected(self, field, message, **overrides):
        users_before = User.objects.count()
        response = self.client.post(self.url, self.data(**overrides))

        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], field, message)
        self.assertContains(response, message, html=False)
        self.assertEqual(User.objects.count(), users_before)

    def test_form_has_required_fields(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context['form'].fields),
            ['first_name', 'email', 'password1', 'password2'],
        )

    def test_valid_registration_creates_account_usable_for_login(self):
        response = self.client.post(self.url, self.data(email='Anna@Example.com'), follow=True)

        self.assertRedirects(response, reverse('panel'))
        self.assertContains(response, 'Welcome, Anna! Your account has been created.')
        self.assertContains(response, 'Hello, Anna')
        user = User.objects.get(email='anna@example.com')
        self.assertEqual(user.first_name, 'Anna')
        self.assertNotIn(PASSWORD, user.password)
        self.assertEqual(authenticate(username='anna@example.com', password=PASSWORD), user)
        self.assertEqual(self.client.session[SESSION_KEY], str(user.pk))

    def test_duplicate_email_is_rejected_regardless_of_case(self):
        User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        message = 'A user with this e-mail address already exists.'

        for email in ('anna@example.com', 'ANNA@Example.com'):
            with self.subTest(email=email):
                self.assert_rejected('email', message, email=email)

    def test_invalid_email_is_rejected(self):
        self.assert_rejected('email', 'Enter a valid e-mail address.', email='not-an-email')

    def test_missing_email_is_rejected(self):
        self.assert_rejected('email', 'Enter your e-mail address.', email='')

    def test_blank_first_name_is_rejected(self):
        self.assert_rejected('first_name', 'Enter your first name.', first_name='   ')

    def test_missing_password_is_rejected(self):
        self.assert_rejected('password1', 'This field is required.', password1='', password2='')

    def test_different_passwords_are_rejected(self):
        response = self.client.post(self.url, self.data(password2='Different-Passw0rd!'))

        self.assertTrue(response.context['form'].has_error('password2', 'password_mismatch'))
        self.assertFalse(User.objects.exists())

    def test_weak_password_is_rejected(self):
        response = self.client.post(self.url, self.data(password1='12345', password2='12345'))

        self.assertTrue(response.context['form'].has_error('password2', 'password_too_short'))
        self.assertFalse(User.objects.exists())

    def test_customer_cannot_grant_themselves_permissions(self):
        self.client.post(self.url, self.data(is_staff='on', is_superuser='on'))

        user = User.objects.get()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_csrf_token_is_required(self):
        response = Client(enforce_csrf_checks=True).post(self.url, self.data())

        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.exists())
