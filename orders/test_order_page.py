import re

from django.test import SimpleTestCase

from .barcodes import QUIET_ZONE, barcode_svg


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
