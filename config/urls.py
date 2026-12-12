"""URL configuration for the RentOven project."""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from accounts.views import PanelView

urlpatterns = [
    path('', TemplateView.as_view(template_name='home.html'), name='home'),
    path('panel/', PanelView.as_view(), name='panel'),
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('orders/', include('orders.urls')),
]
