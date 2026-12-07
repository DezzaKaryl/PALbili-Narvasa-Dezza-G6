from django.contrib import admin

from .models import Order, OrderItem, Store


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "address", "is_active")
    list_filter = ("is_active",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "rider", "store", "status", "created_at")
    list_filter = ("status", "store")
    inlines = [OrderItemInline]
