"""A6 package label for an order, built as a PDF in memory from the data in the database."""
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from reportlab.graphics.barcode import code128
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A6
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONT_DIR = Path(__file__).resolve().parent / 'fonts'
REGULAR = 'DejaVuSans'
BOLD = 'DejaVuSans-Bold'

# Same palette as the website.
BRICK = HexColor('#9a3d26')
CREAM = HexColor('#fffcf6')
INK = HexColor('#2e231d')
MUTED = HexColor('#6b5b50')

PAGE_WIDTH, PAGE_HEIGHT = A6  # 105 x 148 mm, a common parcel label size
MARGIN = 7 * mm
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN


def _register_fonts():
    # DejaVu Sans is bundled because reportlab's built-in fonts have no Polish letters (ą, ę, ś, ż...).
    registered = pdfmetrics.getRegisteredFontNames()
    for name, filename in ((REGULAR, 'DejaVuSans.ttf'), (BOLD, 'DejaVuSans-Bold.ttf')):
        if name not in registered:
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / filename)))


def _fit(text, font, size, width, min_size=7):
    """Shrink the font until the text fits; shorten it with '…' if even the smallest size is too wide."""
    while size > min_size and pdfmetrics.stringWidth(text, font, size) > width:
        size -= 0.5
    if pdfmetrics.stringWidth(text, font, size) > width:
        while text and pdfmetrics.stringWidth(text + '…', font, size) > width:
            text = text[:-1]
        text += '…'
    return text, size


class _Label:
    def __init__(self, pdf):
        self.pdf = pdf
        self.y = PAGE_HEIGHT - MARGIN

    def text(self, value, font=REGULAR, size=9, color=INK, gap=1.5 * mm, x=MARGIN, width=CONTENT_WIDTH):
        value, size = _fit(str(value), font, size, width)
        self.y -= size
        self.pdf.setFont(font, size)
        self.pdf.setFillColor(color)
        self.pdf.drawString(x, self.y, value)
        self.y -= gap

    def caption(self, value):
        self.text(value.upper(), font=BOLD, size=7, color=MUTED, gap=1 * mm)

    def rule(self, space=3 * mm):
        self.y -= space
        self.pdf.setStrokeColor(MUTED)
        self.pdf.setLineWidth(0.5)
        self.pdf.line(MARGIN, self.y, PAGE_WIDTH - MARGIN, self.y)
        self.y -= space


def _header(pdf, label):
    band = 12 * mm
    pdf.setFillColor(BRICK)
    pdf.rect(0, PAGE_HEIGHT - band, PAGE_WIDTH, band, stroke=0, fill=1)
    pdf.setFillColor(CREAM)
    pdf.setFont(BOLD, 13)
    pdf.drawString(MARGIN, PAGE_HEIGHT - band + 4 * mm, 'RentOven')
    pdf.setFont(BOLD, 8)
    pdf.drawRightString(PAGE_WIDTH - MARGIN, PAGE_HEIGHT - band + 4.5 * mm, 'CERAMICS FOR FIRING')
    label.y = PAGE_HEIGHT - band - 4 * mm


def _barcode(pdf, label, number):
    bar_height = 16 * mm
    bar_width = 0.5 * mm
    barcode = code128.Code128(number, barHeight=bar_height, barWidth=bar_width, quiet=False)
    while barcode.width > CONTENT_WIDTH and bar_width > 0.2 * mm:
        bar_width -= 0.05 * mm
        barcode = code128.Code128(number, barHeight=bar_height, barWidth=bar_width, quiet=False)
    label.y -= bar_height
    barcode.drawOn(pdf, MARGIN + (CONTENT_WIDTH - barcode.width) / 2, label.y)
    label.y -= 2 * mm


def _fragile_footer(pdf):
    box_height = 11 * mm
    pdf.setStrokeColor(BRICK)
    pdf.setLineWidth(1.2)
    pdf.roundRect(MARGIN, MARGIN, CONTENT_WIDTH, box_height, 2 * mm, stroke=1, fill=0)
    pdf.setFillColor(BRICK)
    pdf.setFont(BOLD, 10)
    pdf.drawCentredString(PAGE_WIDTH / 2, MARGIN + 6.2 * mm, '▲  FRAGILE · HANDLE WITH CARE  ▲')
    pdf.setFont(REGULAR, 7)
    pdf.drawCentredString(PAGE_WIDTH / 2, MARGIN + 2.5 * mm, 'Ceramic ware inside · this way up')


def build_label(order):
    """Return a BytesIO with a one-page A6 PDF label for the order."""
    _register_fonts()
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A6)
    pdf.setTitle(f'Package label {order.number}')
    pdf.setAuthor('RentOven')
    pdf.setSubject(f'Order {order.number}')

    label = _Label(pdf)
    _header(pdf, label)

    label.caption('Order')
    label.text(order.number, font=BOLD, size=20, gap=2 * mm)
    _barcode(pdf, label, order.number)

    label.rule()
    label.caption('To')
    label.text(settings.WORKSHOP_NAME, font=BOLD, size=10)
    for line in settings.WORKSHOP_ADDRESS_LINES:
        label.text(line, font=BOLD, size=10)

    label.rule()
    customer = order.customer
    label.caption('From')
    label.text(customer.get_full_name() or customer.first_name, font=BOLD, size=10)
    label.text(customer.email, size=8)

    label.rule()
    label.caption('Contents')
    label.text(f'Firing: {order.firing_type.name}, {order.firing_type.temperature_c} °C', font=BOLD, size=9)
    label.text(f'Items: {order.item_count}', size=9)
    label.text(f'Package: {order.package_dimensions}', size=9)
    label.text(f'Ordered: {timezone.localtime(order.created_at):%d.%m.%Y}', size=9)

    _fragile_footer(pdf)

    pdf.showPage()
    pdf.save()
    buffer.seek(0)
    return buffer
