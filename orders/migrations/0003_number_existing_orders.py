"""Give every order saved before TASK-04.5 a number, in the order they were created."""
from django.db import migrations
from django.db.models import Q
from django.utils import timezone


def number_existing_orders(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    next_in_year = {}
    for order in Order.objects.filter(Q(number__isnull=True) | Q(number='')).order_by('created_at', 'id'):
        year = timezone.localtime(order.created_at).year
        prefix = f'RO-{year}-'
        if year not in next_in_year:
            taken = [
                int(number.removeprefix(prefix))
                for number in Order.objects.filter(number__startswith=prefix).values_list('number', flat=True)
            ]
            next_in_year[year] = max(taken, default=0) + 1
        order.number = f'{prefix}{next_in_year[year]:04d}'
        next_in_year[year] += 1
        order.save(update_fields=['number'])


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0002_lower_item_and_package_limits'),
    ]

    operations = [
        migrations.RunPython(number_existing_orders, migrations.RunPython.noop),
    ]
