from django.contrib import admin

from .models import Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Basic admin view of orders, useful for checking data until the staff panel exists."""

    list_display = ('__str__', 'customer', 'item_count', 'package_dimensions', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('number', 'customer__email', 'customer__first_name')
    list_select_related = ('customer',)
    readonly_fields = ('number', 'created_at', 'updated_at')
    autocomplete_fields = ('customer',)
    date_hierarchy = 'created_at'

    @admin.display(description='package size')
    def package_dimensions(self, obj):
        return obj.package_dimensions
