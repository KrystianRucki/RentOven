"""Code128 barcode as an SVG path, the same code as on the package label."""
from reportlab.graphics.barcode.code128 import Code128

# Scanners need empty space of at least 10 bar widths on both sides.
QUIET_ZONE = 10


def barcode_svg(value):
    """Return the total width and the path data of the bars, in units of the narrowest bar (height 1)."""
    barcode = Code128(value, quiet=False)
    barcode.validate()
    barcode.encode()
    barcode.decompose()

    x = QUIET_ZONE
    bars = []
    # reportlab describes the code as letters: capital = bar, small = space, A/a = 1 wide, B/b = 2 ...
    for letter in barcode.decomposed:
        width = ord(letter.upper()) - ord('A') + 1
        if letter.isupper():
            bars.append(f'M{x} 0h{width}v1h-{width}z')
        x += width
    return {'width': x + QUIET_ZONE, 'path': ''.join(bars)}
