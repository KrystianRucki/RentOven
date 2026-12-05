from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm

from .models import User


class RegistrationForm(BaseUserCreationForm):
    """Creates a customer account from a first name, e-mail address and password."""

    class Meta:
        model = User
        fields = ('first_name', 'email')
        error_messages = {
            'first_name': {'required': 'Enter your first name.'},
            'email': {
                'required': 'Enter your e-mail address.',
                'invalid': 'Enter a valid e-mail address.',
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['first_name'].widget.attrs.update(
            {'autocomplete': 'given-name', 'placeholder': 'e.g. Anna', 'autofocus': True}
        )
        self.fields['email'].widget.attrs.update(
            {'autocomplete': 'email', 'placeholder': 'you@example.com'}
        )
        self.fields['password1'].widget.attrs.update({'autocomplete': 'new-password'})
        self.fields['password2'].widget.attrs.update({'autocomplete': 'new-password'})
        self.fields['password2'].help_text = 'Enter the same password again.'

    def clean_email(self):
        # Normalize before the uniqueness check, so different letter case is a duplicate.
        return User.objects.normalize_email(self.cleaned_data['email'])


class LoginForm(AuthenticationForm):
    """Sign-in form: e-mail address + password."""

    error_messages = {
        'invalid_login': 'Incorrect e-mail address or password.',
        'inactive': 'This account is inactive.',
    }

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields['username'].widget.attrs.update(
            {'autocomplete': 'email', 'placeholder': 'you@example.com'}
        )
        self.fields['password'].widget.attrs.update({'autocomplete': 'current-password'})
