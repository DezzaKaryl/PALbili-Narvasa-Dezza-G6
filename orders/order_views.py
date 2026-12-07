from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required

from .forms import OrderForm, get_item_formset
from .models import Order


@role_required("customer")
def order_list(request):
    """READ: a customer sees only their own orders."""
    orders = (
        Order.objects.filter(customer=request.user)
        .select_related("store", "rider")
        .prefetch_related("items")
    )
    return render(request, "orders/order_list.html", {"orders": orders})


@role_required("customer")
def order_create(request):
    """CREATE: place a new shopping request with one or more items."""
    ItemFormSet = get_item_formset(extra=4, can_delete=False)
    initial = {}
    if request.method == "GET":
        store_param = request.GET.get("store", "").strip()
        if store_param.isdigit():
            initial["store"] = int(store_param)
        if request.user.address:
            initial["delivery_address"] = request.user.address
    form = OrderForm(request.POST or None, user=request.user, initial=initial)
    formset = ItemFormSet(request.POST or None, prefix="items")

    if request.method == "POST":
        form_valid = form.is_valid()
        formset_valid = formset.is_valid()
        if form_valid and formset_valid:
            with transaction.atomic():
                pending_count = Order.objects.filter(
                    customer=request.user, status=Order.Status.PENDING
                ).count()
                if pending_count >= Order.MAX_PENDING_PER_CUSTOMER:
                    messages.error(
                        request,
                        f"You already have {pending_count} pending orders. "
                        "Please wait for a rider to accept one before placing another.",
                    )
                    return redirect("order_list")

                order = form.save(commit=False)
                order.customer = request.user  # link the record to its owner
                order.save()
                formset.instance = order
                formset.save()
            messages.success(
                request, f"Order #{order.pk} was placed. A rider will accept it soon."
            )
            return redirect("order_detail", pk=order.pk)
        messages.error(request, "Your order was not saved. Please fix the errors below.")

    return render(
        request,
        "orders/order_form.html",
        {"form": form, "formset": formset, "page_title": "Place a new order"},
    )


@login_required
def order_detail(request, pk):
    """READ: one order. Customers see their own; riders see pending or assigned ones; admins see all."""
    order = get_object_or_404(
        Order.objects.select_related("store", "customer", "rider").prefetch_related("items"),
        pk=pk,
    )
    user = request.user
    allowed = (
        user.role == "admin"
        or order.customer_id == user.pk
        or (
            user.role == "rider"
            and (order.rider_id == user.pk or order.status == Order.Status.PENDING)
        )
    )
    if not allowed:
        raise PermissionDenied("You are not allowed to view that order.")
    return render(
        request,
        "orders/order_detail.html",
        {"order": order, "items": order.items.all()},
    )


@role_required("customer")
def order_edit(request, pk):
    """UPDATE: a customer can change their own order while it is still pending."""
    order = get_object_or_404(Order, pk=pk, customer=request.user)
    if order.status != Order.Status.PENDING:
        messages.error(request, "Only pending orders can be edited.")
        return redirect("order_detail", pk=order.pk)

    ItemFormSet = get_item_formset(extra=2, can_delete=True)
    form = OrderForm(request.POST or None, instance=order, user=request.user)
    formset = ItemFormSet(request.POST or None, instance=order, prefix="items")

    if request.method == "POST":
        form_valid = form.is_valid()
        formset_valid = formset.is_valid()
        if form_valid and formset_valid:
            with transaction.atomic():
                locked_order = get_object_or_404(
                    Order.objects.select_for_update(), pk=pk, customer=request.user
                )
                if locked_order.status != Order.Status.PENDING:
                    messages.error(request, "Only pending orders can be edited.")
                    return redirect("order_detail", pk=locked_order.pk)
                form.save()
                formset.save()
            messages.success(request, f"Order #{order.pk} was updated.")
            return redirect("order_detail", pk=order.pk)
        messages.error(request, "Your changes were not saved. Please fix the errors below.")

    return render(
        request,
        "orders/order_form.html",
        {"form": form, "formset": formset, "page_title": f"Edit order #{order.pk}"},
    )


@role_required("customer")
def order_delete(request, pk):
    """DELETE: a customer can cancel (delete) their own order while it is still pending."""
    order = get_object_or_404(
        Order.objects.select_related("store"), pk=pk, customer=request.user
    )
    if order.status != Order.Status.PENDING:
        messages.error(request, "Only pending orders can be deleted.")
        return redirect("order_detail", pk=order.pk)
    if request.method == "POST":
        with transaction.atomic():
            locked_order = get_object_or_404(
                Order.objects.select_for_update(), pk=pk, customer=request.user
            )
            if locked_order.status != Order.Status.PENDING:
                messages.error(request, "Only pending orders can be deleted.")
                return redirect("order_detail", pk=locked_order.pk)
            number = locked_order.pk
            locked_order.delete()
        messages.success(request, f"Order #{number} was deleted.")
        return redirect("order_list")
    return render(request, "orders/order_confirm_delete.html", {"order": order})
