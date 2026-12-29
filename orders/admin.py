from django.contrib import admin

from .models import FiringType, Order


@admin.register(FiringType)
class FiringTypeAdmin(admin.ModelAdmin):
    """Firing types customers choose from; a type used by orders cannot be deleted."""

    list_display = ('name', 'temperature_c')
    search_fields = ('name',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Basic admin view of orders, useful for checking data until the staff panel exists."""

    list_display = (
        '__str__', 'customer', 'firing_type', 'item_count', 'package_dimensions',
        'weight_kg', 'price_pln', 'status', 'created_at',
    )
    list_filter = ('status', 'firing_type', 'created_at')
    search_fields = ('number', 'customer__email', 'customer__first_name')
    list_select_related = ('customer', 'firing_type')
    readonly_fields = ('number', 'created_at', 'updated_at')
    autocomplete_fields = ('customer',)
    date_hierarchy = 'created_at'

    @admin.display(description='package size')
    def package_dimensions(self, obj):
        return obj.package_dimensions
