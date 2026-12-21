from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class RegistrationPageRenderingTests(TestCase):
    url = reverse('accounts:register')

    def test_page_uses_base_layout_with_styles_and_script(self):
        response = self.client.get(self.url)

        self.assertTemplateUsed(response, 'base.html')
        self.assertTemplateUsed(response, 'accounts/register.html')
        self.assertContains(response, '<title>Create account | RentOven</title>', html=True)
        self.assertContains(response, 'css/main.css')
        self.assertContains(response, 'css/forms.css')
        self.assertContains(response, 'js/register.js')
        self.assertContains(response, 'js/password-toggle.js')

    def test_static_assets_exist(self):
        for path in ('css/main.css', 'css/forms.css', 'js/register.js', 'js/password-toggle.js'):
            with self.subTest(path=path):
                self.assertIsNotNone(finders.find(path))

    def test_fields_have_labels_and_autocomplete(self):
        response = self.client.get(self.url)

        for field_id, autocomplete in (
            ('id_first_name', 'given-name'),
            ('id_email', 'email'),
            ('id_password1', 'new-password'),
            ('id_password2', 'new-password'),
        ):
            with self.subTest(field=field_id):
                self.assertContains(response, f'for="{field_id}"')
                self.assertContains(response, f'autocomplete="{autocomplete}"')

    def test_errors_are_shown_inline_and_marked_invalid(self):
        response = self.client.post(
            self.url,
            {'first_name': '', 'email': 'not-an-email', 'password1': 'x', 'password2': 'y'},
        )

        self.assertContains(response, 'field--invalid')
        self.assertContains(response, 'class="field__errors"')
        self.assertContains(response, 'aria-invalid="true"')
        self.assertContains(response, 'Enter your first name.')
        self.assertContains(response, 'Enter a valid e-mail address.')

    def test_submitted_values_are_kept_but_passwords_are_not(self):
        response = self.client.post(
            self.url,
            {'first_name': 'Anna', 'email': 'anna@example.com', 'password1': 'Secret-123x', 'password2': 'other'},
        )

        self.assertContains(response, 'value="Anna"')
        self.assertContains(response, 'value="anna@example.com"')
        self.assertNotContains(response, 'Secret-123x')

    def test_success_message_is_shown_once_on_panel(self):
        data = {'first_name': 'Anna', 'email': 'anna@example.com',
                'password1': 'Str0ng-Passw0rd!', 'password2': 'Str0ng-Passw0rd!'}

        response = self.client.post(self.url, data, follow=True)

        self.assertContains(response, 'class="alert alert--success"')
        self.assertTemplateUsed(response, 'orders/order_list.html')
        self.assertNotContains(self.client.get(reverse('panel')), 'alert--success')
