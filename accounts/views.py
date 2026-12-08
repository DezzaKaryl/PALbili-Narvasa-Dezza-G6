from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from orders.models import Order, Store

from .decorators import role_required
from .forms import AdminUserForm, ProfileForm, RegistrationForm
from .models import StoredFile, User


class CustomLoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        display_name = self.request.user.first_name or self.request.user.username
        messages.success(self.request, f"Welcome back, {display_name}!")
        return response


class CustomLogoutView(auth_views.LogoutView):
    def post(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            messages.success(request, "You have been logged out.")
        return super().post(request, *args, **kwargs)


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = RegistrationForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Account created! You can now log in.")
            return redirect("login")
        messages.error(request, "Please fix the errors below.")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def dashboard(request):
    """Sends each user to the dashboard that matches their role."""
    routes = {
        User.Role.CUSTOMER: "customer_dashboard",
        User.Role.RIDER: "rider_dashboard",
        User.Role.ADMIN: "admin_dashboard",
    }
    return redirect(routes.get(request.user.role, "customer_dashboard"))


@role_required("customer")
def customer_dashboard(request):
    orders = Order.objects.filter(customer=request.user)
    context = {
        "recent_orders": orders.select_related("store", "rider").prefetch_related("items")[:5],
        "open_count": orders.filter(status__in=Order.OPEN_STATUSES).count(),
    }
    return render(request, "accounts/customer_dashboard.html", context)


@role_required("rider")
def rider_dashboard(request):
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
    delivered_count = Order.objects.filter(
        rider=request.user, status=Order.Status.DELIVERED
    ).count()
    context = {
        "available_orders": available_orders[:5],
        "available_count": available_orders.count(),
        "active_deliveries": active_deliveries,
        "active_count": active_deliveries.count(),
        "delivered_count": delivered_count,
        "max_active": Order.MAX_ACTIVE_PER_RIDER,
    }
    return render(request, "accounts/rider_dashboard.html", context)


@role_required("admin")
def admin_dashboard(request):
    context = {
        "total_users": User.objects.count(),
        "total_customers": User.objects.filter(role=User.Role.CUSTOMER).count(),
        "total_riders": User.objects.filter(role=User.Role.RIDER).count(),
        "total_stores": Store.objects.count(),
        "active_stores": Store.objects.filter(is_active=True).count(),
        "total_orders": Order.objects.count(),
        "open_orders": Order.objects.filter(status__in=Order.OPEN_STATUSES).count(),
        "recent_orders": (
            Order.objects.select_related("store", "customer", "rider")
            .prefetch_related("items")[:5]
        ),
    }
    return render(request, "accounts/admin_dashboard.html", context)


@role_required("admin")
def admin_user_list(request):
    users = User.objects.all().order_by("-date_joined")
    return render(request, "accounts/admin_user_list.html", {"users": users})


@role_required("admin")
def admin_user_edit(request, pk):
    target_user = get_object_or_404(User, pk=pk)
    form = AdminUserForm(
        request.POST or None, instance=target_user, acting_user=request.user
    )
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, f"User '{target_user.username}' was updated.")
            return redirect("admin_user_list")
        messages.error(request, "Could not update user. Please fix the errors below.")
    return render(
        request,
        "accounts/admin_user_form.html",
        {"form": form, "target_user": target_user},
    )


@login_required
def profile(request):
    return render(request, "accounts/profile.html")


@login_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile was updated.")
            return redirect("profile")
        messages.error(request, "Could not update your profile. Check the errors below.")
    return render(request, "accounts/profile_edit.html", {"form": form})


@login_required
def media_file(request, name):
    """Serve an uploaded file from the database to its owner (or an administrator)."""
    photo = request.user.profile_photo
    if request.user.role != User.Role.ADMIN and (not photo or name != photo.name):
        raise Http404
    stored = get_object_or_404(StoredFile, name=name)
    return HttpResponse(bytes(stored.content), content_type=stored.content_type)
