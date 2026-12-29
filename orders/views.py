from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.http import FileResponse
from django.views.generic import CreateView, DetailView, ListView, View
from django.views.generic.detail import SingleObjectMixin

from .barcodes import barcode_svg
from .forms import OrderForm
from .labels import build_label
from .models import MAX_ITEMS, MAX_PACKAGE_SIDE_CM, Order


class CustomerOrderMixin(LoginRequiredMixin):
    """Only signed-in customers, and only their own orders: anyone else's order is a 404."""

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user)


class OrderListView(CustomerOrderMixin, ListView):
    """The customer panel ("My orders"): the signed-in customer's orders, newest first.

    The orders are read from the database here and passed to the template as `orders`.
    ?show=active|completed|all picks the tab; anything else means the active orders.
    """

    COMPLETED = Q(status=Order.Status.COLLECTED)
    TABS = {
        'active': ('Active', ~COMPLETED),
        'completed': ('Completed', COMPLETED),
        'all': ('All', Q()),
    }
    DEFAULT_TAB = 'active'

    model = Order
    template_name = 'orders/order_list.html'
    context_object_name = 'orders'
    paginate_by = 10

    def get_queryset(self):
        _, condition = self.TABS[self.current_tab]
        # firing_type is shown on every row, so fetch it in the same query.
        return super().get_queryset().filter(condition).select_related('firing_type').order_by('-created_at', '-id')

    @property
    def current_tab(self):
        tab = self.request.GET.get('show')
        return tab if tab in self.TABS else self.DEFAULT_TAB

    def get_context_data(self, **kwargs):
        counts = super().get_queryset().aggregate(
            all=Count('pk'),
            completed=Count('pk', filter=self.COMPLETED),
        )
        counts['active'] = counts['all'] - counts['completed']
        return super().get_context_data(
            current_tab=self.current_tab,
            has_any_orders=counts['all'] > 0,
            tabs=[{'key': key, 'label': label, 'count': counts[key]} for key, (label, _) in self.TABS.items()],
            **kwargs,
        )


class OrderDetailView(CustomerOrderMixin, DetailView):
    """The order page, laid out like a receipt: status, details, weight, price and barcode; later also a timer."""

    model = Order
    template_name = 'orders/order_detail.html'
    context_object_name = 'order'

    def get_queryset(self):
        return super().get_queryset().select_related('firing_type')

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            barcode=barcode_svg(self.object.number),
            workshop_name=settings.WORKSHOP_NAME,
            workshop_address_lines=settings.WORKSHOP_ADDRESS_LINES,
            workshop_email=settings.WORKSHOP_EMAIL,
            workshop_phone=settings.WORKSHOP_PHONE,
            **kwargs,
        )


class OrderLabelView(CustomerOrderMixin, SingleObjectMixin, View):
    """Download the order's A6 package label. The PDF is built on the fly from the current order data."""

    model = Order

    def get_queryset(self):
        return super().get_queryset().select_related('customer', 'firing_type')

    def get(self, request, *args, **kwargs):
        order = self.get_object()
        return FileResponse(
            build_label(order),
            as_attachment=True,
            filename=f'{order.number}-label.pdf',
            content_type='application/pdf',
        )


class OrderCreateView(LoginRequiredMixin, CreateView):
    """New firing order for the signed-in customer; afterwards the customer lands on the order page."""

    model = Order
    form_class = OrderForm
    template_name = 'orders/order_form.html'

    def form_valid(self, form):
        # The owner always comes from the session, never from the submitted data.
        form.instance.customer = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, 'Order received. We will let you know here when its status changes.')
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['max_items'] = MAX_ITEMS
        context['max_package_side_cm'] = MAX_PACKAGE_SIDE_CM
        context['workshop_email'] = settings.WORKSHOP_EMAIL
        context['workshop_phone'] = settings.WORKSHOP_PHONE
        return context

    def get_success_url(self):
        return self.object.get_absolute_url()
