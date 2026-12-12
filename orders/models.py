"""Firing orders placed by customers."""
from django.conf import settings
from django.core.validators import MaxLengthValidator, MaxValueValidator, MinValueValidator
from django.db import IntegrityError, models, transaction
from django.db.models import Q
from django.db.models.functions import Length
from django.urls import reverse
from django.utils import timezone

MAX_ITEMS = 10
MAX_PACKAGE_SIDE_CM = 50
MAX_NOTES_LENGTH = 1000

NUMBER_ATTEMPTS = 5


def order_number_prefix(year):
    return f'RO-{year}-'


def next_order_number(orders, year):
    """Next number in the year, e.g. RO-2026-0001, RO-2026-0002 ... (more than 4 digits after 9999)."""
    prefix = order_number_prefix(year)
    last = (
        orders.filter(number__startswith=prefix)
        # Longest first, so RO-2026-10000 counts as later than RO-2026-9999.
        .order_by(Length('number').desc(), '-number')
        .values_list('number', flat=True)
        .first()
    )
    sequence = int(last.removeprefix(prefix)) + 1 if last else 1
    return f'{prefix}{sequence:04d}'


def _package_side(label):
    return models.PositiveSmallIntegerField(
        label,
        validators=[MinValueValidator(1), MaxValueValidator(MAX_PACKAGE_SIDE_CM)],
        help_text=f'Approximate size in centimetres (1-{MAX_PACKAGE_SIDE_CM}).',
    )


class OrderStatus(models.TextChoices):
    """Order workflow from RO-10: NOWE -> PRZYJĘTE -> WYPALANIE -> GOTOWE DO ODBIORU -> ODEBRANE."""

    NEW = 'NEW', 'New'
    ACCEPTED = 'ACCEPTED', 'Accepted'
    FIRING = 'FIRING', 'Firing'
    READY_FOR_PICKUP = 'READY_FOR_PICKUP', 'Ready for pickup'
    COLLECTED = 'COLLECTED', 'Collected'


class Order(models.Model):
    """A customer's request to fire ceramic ware, tracked through a fixed set of statuses."""

    Status = OrderStatus

    # Given by the system on the first save, see save(); never typed in by anyone.
    number = models.CharField('order number', max_length=20, unique=True, blank=True, editable=False)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name='customer',
    )
    item_count = models.PositiveSmallIntegerField(
        'number of items',
        validators=[MinValueValidator(1), MaxValueValidator(MAX_ITEMS)],
    )
    package_length_cm = _package_side('package length (cm)')
    package_width_cm = _package_side('package width (cm)')
    package_height_cm = _package_side('package height (cm)')
    # TextField's max_length only limits the form widget, so the validator enforces it on the model too.
    notes = models.TextField(
        'notes',
        max_length=MAX_NOTES_LENGTH,
        blank=True,
        validators=[MaxLengthValidator(MAX_NOTES_LENGTH)],
    )
    status = models.CharField('status', max_length=20, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField('created', auto_now_add=True)
    updated_at = models.DateTimeField('last updated', auto_now=True)

    class Meta:
        verbose_name = 'order'
        verbose_name_plural = 'orders'
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['customer', '-created_at'], name='order_customer_created_idx'),
        ]
        constraints = [
            # The database itself rejects values outside the allowed ranges and statuses,
            # even if something writes to it without going through Django validation.
            models.CheckConstraint(
                condition=Q(status__in=OrderStatus.values),
                name='order_status_valid',
            ),
            models.CheckConstraint(
                condition=Q(item_count__gte=1) & Q(item_count__lte=MAX_ITEMS),
                name='order_item_count_range',
            ),
            models.CheckConstraint(
                condition=(
                    Q(package_length_cm__gte=1) & Q(package_length_cm__lte=MAX_PACKAGE_SIDE_CM)
                    & Q(package_width_cm__gte=1) & Q(package_width_cm__lte=MAX_PACKAGE_SIDE_CM)
                    & Q(package_height_cm__gte=1) & Q(package_height_cm__lte=MAX_PACKAGE_SIDE_CM)
                ),
                name='order_package_size_range',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.number:
            return super().save(*args, **kwargs)

        year = timezone.localdate().year
        for attempt in range(1, NUMBER_ATTEMPTS + 1):
            self.number = next_order_number(Order.objects.all(), year)
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                # Two orders saved at the same moment can pick the same number; the unique
                # column rejects the second one, which then simply takes the next number.
                taken = Order.objects.filter(number=self.number).exists()
                self.number = ''
                if not taken or attempt == NUMBER_ATTEMPTS:
                    raise

    def __str__(self):
        return self.number or f'Order #{self.pk}'

    def get_absolute_url(self):
        return reverse('orders:detail', args=[self.pk])

    @property
    def package_dimensions(self):
        """Human-readable package size, e.g. '40 × 30 × 25 cm'."""
        return f'{self.package_length_cm} × {self.package_width_cm} × {self.package_height_cm} cm'
