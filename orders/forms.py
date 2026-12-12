from django import forms
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator

from .models import MAX_ITEMS, MAX_NOTES_LENGTH, MAX_PACKAGE_SIDE_CM, FiringType, Order

PACKAGE_SIDES = {
    'package_length_cm': 'length',
    'package_width_cm': 'width',
    'package_height_cm': 'height',
}


def workshop_contact():
    """'e-mail' or 'e-mail or call phone', depending on what the workshop has configured."""
    contact = f'e-mail us at {settings.WORKSHOP_EMAIL}'
    if settings.WORKSHOP_PHONE:
        contact += f' or call {settings.WORKSHOP_PHONE}'
    return contact


def _limit(field, minimum, maximum):
    """Give an integer form field explicit bounds (validation and the input's min/max attributes)."""
    field.min_value, field.max_value = minimum, maximum
    field.validators = [MinValueValidator(minimum), MaxValueValidator(maximum)]
    field.widget.attrs.update({'min': minimum, 'max': maximum, 'step': 1})


def item_limit_message():
    return (
        f'You can send up to {MAX_ITEMS} items in one order. '
        f'For larger orders please {workshop_contact()}.'
    )


class OrderForm(forms.ModelForm):
    """What the customer fills in. Customer, status and number are set by the system, never by the form."""

    class Meta:
        model = Order
        fields = ('firing_type', 'item_count', 'package_length_cm', 'package_width_cm', 'package_height_cm', 'notes')
        labels = {
            'firing_type': 'Firing type',
            'item_count': 'Number of items',
            'package_length_cm': 'Length',
            'package_width_cm': 'Width',
            'package_height_cm': 'Height',
            'notes': 'Notes',
        }
        help_texts = {
            'firing_type': '',
            'item_count': f'How many pieces are in the package, up to {MAX_ITEMS}.',
            'package_length_cm': '',
            'package_width_cm': '',
            'package_height_cm': '',
            'notes': f'Optional, up to {MAX_NOTES_LENGTH} characters.',
        }

        widgets = {
            'firing_type': forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        firing = self.fields['firing_type']
        firing.queryset = FiringType.objects.all()
        firing.empty_label = None  # radio buttons: no "---------" option
        firing.error_messages.update({
            'required': 'Choose a firing type.',
            'invalid_choice': 'Choose one of the firing types listed.',
        })

        items = self.fields['item_count']
        _limit(items, 1, MAX_ITEMS)
        items.error_messages.update({
            'required': 'Enter the number of items.',
            'invalid': 'Enter a whole number of items.',
            'min_value': 'An order needs at least 1 item.',
            # Built here, not at import time, so a changed contact in settings is always used.
            'max_value': item_limit_message(),
        })

        for name, side in PACKAGE_SIDES.items():
            _limit(self.fields[name], 1, MAX_PACKAGE_SIDE_CM)
            self.fields[name].error_messages.update({
                'required': f'Enter the package {side} in cm.',
                'invalid': f'Enter the package {side} as a whole number of cm.',
                'min_value': f'The package {side} must be at least 1 cm.',
                'max_value': f'The package {side} can be at most {MAX_PACKAGE_SIDE_CM} cm.',
            })

        self.fields['notes'].error_messages['max_length'] = (
            f'Notes can be at most {MAX_NOTES_LENGTH} characters (you entered %(show_value)d).'
        )
