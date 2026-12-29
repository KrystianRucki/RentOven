import re

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .barcodes import QUIET_ZONE, barcode_svg
from .tests import make_order

User = get_user_model()


def element_widths(path):
    """Widths of bars and spaces in turn, read back from the SVG path."""
    bars = [(int(x), int(width)) for x, width in re.findall(r'M(\d+) 0h(\d+)', path)]
    widths = []
    for (x, width), following in zip(bars, bars[1:] + [None]):
        widths.append(width)
        if following:
            widths.append(following[0] - x - width)
    return bars, widths


class BarcodeSvgTests(SimpleTestCase):
    def test_bars_form_a_complete_code128(self):
        barcode = barcode_svg('RO-2026-0001')

        bars, widths = element_widths(barcode['path'])

        # Patterns from the Code128 standard: start code B and the stop code.
        self.assertEqual(widths[:6], [2, 1, 1, 2, 1, 4])
        self.assertEqual(widths[-7:], [2, 3, 3, 1, 1, 1, 2])
        # Every symbol is 6 elements and 11 units wide; the stop code has one more 2-unit bar.
        self.assertEqual((len(widths) - 1) % 6, 0)
        self.assertEqual(sum(widths), (len(widths) - 1) // 6 * 11 + 2)
        self.assertEqual(bars[0][0], QUIET_ZONE)
        self.assertEqual(barcode['width'], sum(widths) + 2 * QUIET_ZONE)

    def test_different_numbers_give_different_codes(self):
        self.assertNotEqual(barcode_svg('RO-2026-0001'), barcode_svg('RO-2026-0002'))


class OrderReceiptTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password='Str0ng-Passw0rd!')

    def setUp(self):
        self.client.force_login(self.anna)

    def page(self, **order):
        self.order = make_order(self.anna, **order)
        return self.client.get(self.order.get_absolute_url())

    @override_settings(WORKSHOP_NAME='Test kiln', WORKSHOP_ADDRESS_LINES=['Gliniana 1', '00-001'], WORKSHOP_PHONE='123')
    def test_header_shows_the_workshop_from_settings(self):
        response = self.page()

        for text in ('Test kiln', '<p>Gliniana 1</p>', '<p>00-001</p>', 'Tel: 123'):
            self.assertContains(response, text)

    def test_shows_status_badge_barcode_and_link_back(self):
        response = self.page(status='READY_FOR_PICKUP')

        self.assertContains(
            response, '<span class="status status--ready_for_pickup">Ready for pickup</span>', html=True)
        self.assertContains(response, barcode_svg(self.order.number)['path'])
        self.assertContains(response, f'<a href="{reverse("panel")}">← Back to your orders</a>', html=True)

    def test_hint_disappears_once_weight_and_price_are_set(self):
        self.assertContains(self.page(weight_kg='2'), 'The workshop fills in missing values')
        self.assertNotContains(self.page(weight_kg='2', price_pln='50'), 'The workshop fills in missing values')

    def test_notes_row_is_shown_only_when_there_are_notes(self):
        self.assertContains(self.page(notes='Thin necks'), '<dt>Notes</dt>')
        self.assertNotContains(self.page(notes=''), '<dt>Notes</dt>')
