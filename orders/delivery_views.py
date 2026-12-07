from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required

from .models import Order


@role_required("rider")
def delivery_list(request):
    """Riders view available pending requests, their active deliveries, and completed history."""
    available_orders = (
        Order.objects.filter(status=Order.Status.PENDING, rider__isnull=True)
        .select_related("store", "customer")
        .prefetch_related("items")
    )
    active_deliveries = (
        Order.objects.filter(rider=request.user, status__in=Order.ACTIVE_STATUSES)
        .select_related("store", "customer")
        .prefetch_related("items")
    )
    delivery_history = (
        Order.objects.filter(rider=request.user, status=Order.Status.DELIVERED)
        .select_related("store", "customer")
        .prefetch_related("items")
    )
    return render(
        request,
        "orders/delivery_list.html",
        {
            "available_orders": available_orders,
            "active_deliveries": active_deliveries,
            "delivery_history": delivery_history,
            "max_active": Order.MAX_ACTIVE_PER_RIDER,
        },
    )


@role_required("rider")
@require_POST
def delivery_accept(request, pk):
    """POST-only: atomically assign a pending order to the logged-in rider."""
    with transaction.atomic():
        order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
        if order.status != Order.Status.PENDING or order.rider_id is not None:
            messages.error(
                request,
                f"Order #{order.pk} is no longer available and cannot be accepted.",
            )
            return redirect("delivery_list")

        active_count = Order.objects.filter(
            rider=request.user, status__in=Order.ACTIVE_STATUSES
        ).count()
        if active_count >= Order.MAX_ACTIVE_PER_RIDER:
            messages.error(
                request,
                f"You already have {active_count} active deliveries "
                f"(maximum {Order.MAX_ACTIVE_PER_RIDER}). "
                "Complete an active delivery before accepting another.",
            )
            return redirect("delivery_list")

        order.rider = request.user
        order.status = Order.Status.ACCEPTED
        order.save(update_fields=["rider", "status", "updated_at"])

    messages.success(request, f"You accepted Order #{order.pk}.")
    return redirect("order_detail", pk=order.pk)


@role_required("rider")
@require_POST
def delivery_advance_status(request, pk):
    """POST-only: move an assigned delivery to its next valid status."""
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(), pk=pk, rider=request.user
        )
        next_status = order.next_status
        if not next_status:
            messages.error(request, f"Order #{order.pk} cannot be advanced further.")
            return redirect("order_detail", pk=order.pk)

        order.status = next_status
        order.save(update_fields=["status", "updated_at"])

    messages.success(
        request, f"Order #{order.pk} updated to: {order.get_status_display()}."
    )
    return redirect("order_detail", pk=order.pk)


@role_required("admin")
def admin_order_list(request):
    """Admins can inspect all orders across customers and riders, with optional status filter."""
    status_filter = request.GET.get("status", "").strip()
    orders = Order.objects.select_related("store", "customer", "rider").prefetch_related(
        "items"
    )
    if status_filter and status_filter in Order.Status.values:
        orders = orders.filter(status=status_filter)
    else:
        status_filter = ""

    return render(
        request,
        "orders/admin_order_list.html",
        {
            "orders": orders,
            "status_choices": Order.Status.choices,
            "status_filter": status_filter,
        },
    )
