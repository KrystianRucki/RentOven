from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import DetailView

from .models import Order


class CustomerOrderMixin(LoginRequiredMixin):
    """Only signed-in customers, and only their own orders: anyone else's order is a 404."""

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user)


class OrderDetailView(CustomerOrderMixin, DetailView):
    """The order page: confirmation right after ordering, later also status, weight, price and timer."""

    model = Order
    template_name = 'orders/order_detail.html'
    context_object_name = 'order'
