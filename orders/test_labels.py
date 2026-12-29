from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from pypdf import PdfReader
from reportlab.lib.pagesizes import A6

from .labels import build_label
from .models import FiringType, Order

User = get_user_model()

PASSWORD = 'Str0ng-Passw0rd!'


def pdf_text(data):
    reader = PdfReader(BytesIO(data))
    return reader, '\n'.join(page.extract_text() for page in reader.pages)


class LabelPdfTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user(
            email='lucja@example.com', first_name='Łucja', last_name='Żółkiewska', password=PASSWORD,
        )
        cls.order = Order.objects.create(
            customer=cls.customer, firing_type=FiringType.objects.get(name='Glaze'), item_count=4, package_length_cm=40, package_width_cm=30, package_height_cm=25,
        )

    def test_label_is_one_a6_page(self):
        reader, _ = pdf_text(build_label(self.order).getvalue())

        self.assertEqual(len(reader.pages), 1)
        box = reader.pages[0].mediabox
        self.assertAlmostEqual(float(box.width), A6[0], places=1)
        self.assertAlmostEqual(float(box.height), A6[1], places=1)

    def test_label_shows_order_workshop_customer_and_contents(self):
        _, text = pdf_text(build_label(self.order).getvalue())

        for expected in (
            self.order.number,
            'RentOven ceramics workshop',
            'Kozownice Dolne 256',
            '32-128',
            'Łucja Żółkiewska',
            'lucja@example.com',
            'Items: 4',
            'Package: 40 × 30 × 25 cm',
            'FRAGILE',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, text)

    @override_settings(WORKSHOP_NAME='Test kiln', WORKSHOP_ADDRESS_LINES=['Ul. Gliniana 1', '00-001 Testowo'])
    def test_workshop_address_comes_from_settings(self):
        _, text = pdf_text(build_label(self.order).getvalue())

        self.assertIn('Test kiln', text)
        self.assertIn('00-001 Testowo', text)

    def test_label_uses_current_order_data(self):
        self.order.item_count = 7
        self.order.save()

        _, text = pdf_text(build_label(self.order).getvalue())

        self.assertIn('Items: 7', text)

    def test_very_long_customer_name_still_fits(self):
        self.customer.last_name = 'Very-Long-Double-Barrelled-Surname-' * 4
        self.customer.save()

        _, text = pdf_text(build_label(self.order).getvalue())

        self.assertIn('Łucja Very-Long', text)


class LabelDownloadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        cls.bob = User.objects.create_user(email='bob@example.com', first_name='Bob', password=PASSWORD)
        cls.order = Order.objects.create(
            customer=cls.anna, firing_type=FiringType.objects.get(name='Bisque'), item_count=2, package_length_cm=30, package_width_cm=20, package_height_cm=15,
        )
        cls.url = reverse('orders:label', args=[cls.order.pk])

    def test_owner_downloads_the_label_as_a_pdf_file(self):
        self.client.force_login(self.anna)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertEqual(
            response['Content-Disposition'],
            f'attachment; filename="{self.order.number}-label.pdf"',
        )
        data = b''.join(response.streaming_content)
        self.assertTrue(data.startswith(b'%PDF'))
        self.assertIn(self.order.number, pdf_text(data)[1])

    def test_other_customer_gets_404(self):
        self.client.force_login(self.bob)

        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_missing_order_gets_404(self):
        self.client.force_login(self.anna)

        self.assertEqual(self.client.get(reverse('orders:label', args=[999999])).status_code, 404)

    def test_anonymous_visitor_is_sent_to_login(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('accounts:login')}?next={self.url}")

    def test_order_page_shows_number_and_download_button(self):
        self.client.force_login(self.anna)

        response = self.client.get(reverse('orders:detail', args=[self.order.pk]))

        self.assertContains(response, f'<h1 id="order-title" class="receipt__number">{self.order.number}</h1>')
        self.assertContains(response, f'href="{self.url}" download>Download label (PDF)</a>')
