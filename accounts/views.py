from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView as BaseLoginView
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic import CreateView, TemplateView

from .forms import LoginForm, RegistrationForm


@method_decorator(sensitive_post_parameters('password1', 'password2'), name='dispatch')
class RegisterView(CreateView):
    form_class = RegistrationForm
    template_name = 'accounts/register.html'
    success_url = reverse_lazy('home')

    def dispatch(self, request, *args, **kwargs):
        # A signed-in customer has no reason to create another account.
        if request.user.is_authenticated:
            return redirect('panel')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        # Sign the new customer in straight away, so they land on the home page logged in.
        login(self.request, self.object)
        messages.success(self.request, f'Welcome, {self.object.first_name}! Your account has been created.')
        return response


class LoginView(BaseLoginView):
    form_class = LoginForm
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True


class PanelView(LoginRequiredMixin, TemplateView):
    """Customer panel. Anonymous visitors are sent to the login page and back here after signing in."""

    template_name = 'accounts/panel.html'
