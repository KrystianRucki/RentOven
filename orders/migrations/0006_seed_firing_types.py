"""Add the firing types the workshop offers and give existing orders one.

Orders placed before firing types existed get bisque, the first firing every
piece goes through; staff can change it in the admin if needed.
"""
from django.db import migrations

FIRING_TYPES = [
    ('Bisque', 1000),
    ('Glaze', 1300),
]
DEFAULT_FOR_EXISTING_ORDERS = 'Bisque'


def add_firing_types(apps, schema_editor):
    FiringType = apps.get_model('orders', 'FiringType')
    Order = apps.get_model('orders', 'Order')
    for name, temperature_c in FIRING_TYPES:
        FiringType.objects.get_or_create(name=name, defaults={'temperature_c': temperature_c})
    default = FiringType.objects.get(name=DEFAULT_FOR_EXISTING_ORDERS)
    Order.objects.filter(firing_type__isnull=True).update(firing_type=default)


def remove_firing_types(apps, schema_editor):
    # Going back drops the firing_type column (0005), so only the rows need removing here.
    Order = apps.get_model('orders', 'Order')
    FiringType = apps.get_model('orders', 'FiringType')
    Order.objects.update(firing_type=None)
    FiringType.objects.filter(name__in=[name for name, _ in FIRING_TYPES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('orders', '0005_firing_types'),
    ]

    operations = [
        migrations.RunPython(add_firing_types, remove_firing_types),
    ]
