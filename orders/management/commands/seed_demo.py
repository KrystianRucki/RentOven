"""Fill a development database with one demo customer and orders in every status.

Usage: python manage.py migrate && python manage.py seed_demo
"""
import datetime
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from orders.models import FiringType, Order, OrderStatus, next_order_number

DEMO_EMAIL = 'user@example.com'
DEMO_PASSWORD = 'Password123!'

# (days ago, status, firing type, items, (length, width, height) in cm, notes, weight in kg, price in PLN).
# Oldest first. New orders have no weight or price yet; the accepted one is weighed but not priced.
DEMO_ORDERS = [
    (60, OrderStatus.COLLECTED, 'Bisque', 6, (40, 30, 25), 'Six mugs, first firing.', '2.40', '60.00'),
    (45, OrderStatus.COLLECTED, 'Glaze', 6, (40, 30, 25), 'The same six mugs, now glazed.', '2.55', '84.00'),
    (21, OrderStatus.COLLECTED, 'Bisque', 1, (50, 50, 40), 'One large bowl.', '3.80', '45.00'),
    (12, OrderStatus.READY_FOR_PICKUP, 'Glaze', 4, (35, 35, 20), '', '1.95', '56.00'),
    (6, OrderStatus.FIRING, 'Bisque', 10, (50, 40, 30), 'Small test tiles, please keep them in order.', '1.20', '50.00'),
    (3, OrderStatus.ACCEPTED, 'Glaze', 2, (30, 20, 20), 'Two vases with thin necks.', '1.75', None),
    (1, OrderStatus.NEW, 'Bisque', 3, (25, 25, 15), '', None, None),
    (0, OrderStatus.NEW, 'Glaze', 8, (45, 35, 20), 'Eight plates, stacked with paper in between.', None, None),
]


class Command(BaseCommand):
    help = 'Create the demo customer and replace their orders with sample ones (development only).'

    @transaction.atomic
    def handle(self, *args, **options):
        # The demo password is public in the repository, so never create this account on a real site.
        if not settings.DEBUG:
            raise CommandError('seed_demo works only with DEBUG on.')

        User = get_user_model()
        user = User.objects.filter(email=DEMO_EMAIL).first()
        if user is None:
            user = User(email=DEMO_EMAIL, first_name='User')
        user.set_password(DEMO_PASSWORD)
        user.save()

        # Running the command again starts over; other customers' orders are left alone.
        Order.objects.filter(customer=user).delete()
        firing_types = {firing_type.name: firing_type for firing_type in FiringType.objects.all()}
        now = timezone.now()
        for days_ago, status, firing_type, items, (length, width, height), notes, weight, price in DEMO_ORDERS:
            created_at = now - datetime.timedelta(days=days_ago)
            order = Order.objects.create(
                number=next_order_number(Order.objects.all(), timezone.localtime(created_at).year),
                customer=user, status=status, firing_type=firing_types[firing_type], item_count=items,
                package_length_cm=length, package_width_cm=width, package_height_cm=height, notes=notes,
                weight_kg=weight and Decimal(weight), price_pln=price and Decimal(price),
            )
            # created_at is set automatically on save, so backdate it afterwards.
            Order.objects.filter(pk=order.pk).update(created_at=created_at)

        self.stdout.write(self.style.SUCCESS(f'Created {DEMO_EMAIL} with {len(DEMO_ORDERS)} orders.'))
