"""URL configuration for the RentOven project."""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from orders.views import OrderListView

urlpatterns = [
    path('', TemplateView.as_view(template_name='home.html'), name='home'),
    # The customer panel is the list of the customer's own orders (RO-03).
    path('panel/', OrderListView.as_view(), name='panel'),
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('orders/', include('orders.urls')),
]
