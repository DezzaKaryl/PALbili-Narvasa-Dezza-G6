from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required

from .forms import StoreForm
from .models import Store


@login_required
def store_list(request):
    """Everyone can browse stores; admins also see inactive ones and order counts."""
    if request.user.role == "admin":
        stores = Store.objects.annotate(order_count=Count("orders"))
    else:
        stores = Store.objects.filter(is_active=True)
    return render(request, "orders/store_list.html", {"stores": stores})


@role_required("admin")
def store_create(request):
    form = StoreForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            store = form.save()
            messages.success(request, f"Store '{store.name}' was added.")
            return redirect("store_list")
        messages.error(request, "Please fix the errors below.")
    return render(request, "orders/store_form.html", {"form": form, "page_title": "Add store"})


@role_required("admin")
def store_edit(request, pk):
    store = get_object_or_404(Store, pk=pk)
    form = StoreForm(request.POST or None, instance=store)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, f"Store '{store.name}' was updated.")
            return redirect("store_list")
        messages.error(request, "Please fix the errors below.")
    return render(request, "orders/store_form.html", {"form": form, "page_title": "Edit store"})


@role_required("admin")
def store_delete(request, pk):
    store = get_object_or_404(Store, pk=pk)
    if request.method == "POST":
        try:
            store_name = store.name
            store.delete()
            messages.success(request, f"Store '{store_name}' was deleted.")
        except ProtectedError:
            messages.error(
                request,
                f"'{store.name}' has existing orders and cannot be deleted. "
                "Edit it and untick 'Is active' instead.",
            )
        return redirect("store_list")
    return render(request, "orders/store_confirm_delete.html", {"store": store})
