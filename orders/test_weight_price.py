from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Order
from .tests import make_order

User = get_user_model()

PASSWORD = 'Str0ng-Passw0rd!'


class WeightPriceModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.anna = User.objects.create_user(email='anna@example.com', first_name='Anna', password=PASSWORD)
        cls.order = make_order(cls.anna)

    def test_new_order_has_no_weight_or_price(self):
        self.order.full_clean()

        self.assertIsNone(self.order.weight_kg)
        self.assertIsNone(self.order.price_pln)

    def test_values_at_the_limits_are_saved_exactly(self):
        for weight, price in (('0.01', '0.01'), ('4.35', '129.99'), ('100.00', '10000.00')):
            with self.subTest(weight=weight, price=price):
                self.order.weight_kg, self.order.price_pln = Decimal(weight), Decimal(price)
                self.order.full_clean()
                self.order.save()
                self.order.refresh_from_db()
                self.assertEqual((self.order.weight_kg, self.order.price_pln), (Decimal(weight), Decimal(price)))

    def test_values_outside_the_limits_are_rejected(self):
        cases = {
            'weight_kg': ('0', '-1', '100.01', '1.234'),
            'price_pln': ('0', '-5', '10000.01', '9.999'),
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    order = Order.objects.get(pk=self.order.pk)
                    setattr(order, field, Decimal(value))
                    with self.assertRaises(ValidationError) as caught:
                        order.full_clean()
                    self.assertIn(field, caught.exception.message_dict)

    def test_database_rejects_values_outside_the_limits(self):
        for values in ({'weight_kg': 0}, {'weight_kg': 101}, {'price_pln': -1}, {'price_pln': 10001}):
            with self.subTest(values=values):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Order.objects.filter(pk=self.order.pk).update(**values)
