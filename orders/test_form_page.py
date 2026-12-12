from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings
from django.urls import reverse

User = get_user_model()


class OrderFormPageTests(TestCase):
    """Markup the order form's styles and order-form.js rely on."""

    url = reverse('orders:create')

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email='anna@example.com', first_name='Anna', password='Str0ng-Passw0rd!')

    def setUp(self):
        self.client.force_login(self.user)

    def get(self):
        return self.client.get(self.url)

    def test_uses_the_same_field_markup_as_account_forms(self):
        response = self.get()

        self.assertTemplateUsed(response, 'includes/form_field.html')
        self.assertTemplateUsed(response, 'includes/form_errors.html')
        self.assertContains(response, 'class="field__label" for="id_item_count"')
        self.assertContains(response, 'class="button button--block" data-submit')

    def test_account_forms_still_use_the_shared_partial(self):
        self.client.logout()
        for url in (reverse('accounts:login'), reverse('accounts:register')):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertTemplateUsed(response, 'includes/form_fields.html')
                self.assertTemplateUsed(response, 'includes/form_field.html')

    def test_package_sides_are_grouped_in_one_row_with_cm(self):
        response = self.get()

        self.assertContains(response, '<fieldset class="field-group" aria-describedby="package-size-help">')
        self.assertContains(response, '<legend class="field__label">Package size</legend>')
        self.assertContains(response, 'class="field-row"')
        self.assertContains(response, '<span class="field__unit" aria-hidden="true">cm</span>', count=3)
        self.assertContains(response, 'up to 50 cm each side')

    def test_number_inputs_carry_the_limits(self):
        response = self.get()

        self.assertContains(response, 'name="item_count" min="1" max="10" step="1"')
        for name in ('package_length_cm', 'package_width_cm', 'package_height_cm'):
            self.assertContains(response, f'name="{name}" min="1" max="50" step="1"')
        self.assertContains(response, 'maxlength="1000"')

    def test_intro_and_way_back_to_the_panel(self):
        response = self.get()

        self.assertContains(response, 'Tell us what you are sending.')
        self.assertContains(response, f'<a href="{reverse("panel")}">Back to your panel</a>')

    def test_item_limit_popup_shows_workshop_email(self):
        response = self.get()

        self.assertContains(response, 'data-item-limit-dialog data-max-items="10"')
        self.assertContains(response, "That's more than 10 items")
        self.assertContains(response, 'href="mailto:wypalanie.ceramiki@rentoven.pl"')
        self.assertNotContains(response, 'href="tel:')

    @override_settings(WORKSHOP_PHONE='+48 123 456 789')
    def test_item_limit_popup_shows_phone_when_configured(self):
        self.assertContains(self.get(), '<a href="tel:+48123456789">+48 123 456 789</a>')

    def test_order_form_script_is_included_and_exists(self):
        self.assertContains(self.get(), 'js/order-form.js')
        self.assertIsNotNone(finders.find('js/order-form.js'))

    def test_errors_from_server_use_the_shared_error_markup(self):
        response = self.client.post(self.url, {'item_count': '12', 'package_length_cm': '60'})

        self.assertContains(response, '<ul class="field__errors" id="id_item_count_error">')
        self.assertContains(response, 'field field--invalid" data-field="package_length_cm"')
        self.assertContains(response, 'The package length can be at most 50 cm.')
