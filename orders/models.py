from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import CheckConstraint, Q


class Store(models.Model):
    """A participating store that riders can shop from."""

    name = models.CharField(max_length=150, unique=True)
    address = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Order(models.Model):
    """A shopping and delivery request placed by a customer."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending (waiting for a rider)"
        ACCEPTED = "accepted", "Accepted by rider"
        SHOPPING = "shopping", "Rider is shopping"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        DELIVERED = "delivered", "Delivered"

    # Business rules
    DELIVERY_FEE = Decimal("50.00")
    MAX_PENDING_PER_CUSTOMER = 3
    MAX_ACTIVE_PER_RIDER = 3

    ACTIVE_STATUSES = [Status.ACCEPTED, Status.SHOPPING, Status.OUT_FOR_DELIVERY]
    OPEN_STATUSES = [Status.PENDING] + ACTIVE_STATUSES

    # What a rider can do next, and the button label for it
    NEXT_STATUS = {
        Status.ACCEPTED: Status.SHOPPING,
        Status.SHOPPING: Status.OUT_FOR_DELIVERY,
        Status.OUT_FOR_DELIVERY: Status.DELIVERED,
    }
    NEXT_LABEL = {
        Status.ACCEPTED: "Start shopping",
        Status.SHOPPING: "Mark as out for delivery",
        Status.OUT_FOR_DELIVERY: "Mark as delivered",
    }

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders"
    )
    rider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deliveries",
    )
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="orders")
    delivery_address = models.TextField()
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    delivery_fee = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=DELIVERY_FEE,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            CheckConstraint(
                condition=Q(delivery_fee__gte=Decimal("0.00")),
                name="order_delivery_fee_non_negative",
            ),
        ]

    def __str__(self):
        return f"Order #{self.pk} - {self.customer.username} ({self.status})"

    @property
    def items_total(self):
        return sum((item.subtotal for item in self.items.all()), Decimal("0.00"))

    @property
    def total_amount(self):
        return self.items_total + self.delivery_fee

    @property
    def next_status(self):
        return self.NEXT_STATUS.get(self.status)

    @property
    def next_action_label(self):
        return self.NEXT_LABEL.get(self.status)


class OrderItem(models.Model):
    """One product line inside an order."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    name = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    estimated_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    class Meta:
        constraints = [
            CheckConstraint(condition=Q(quantity__gte=1), name="order_item_quantity_gte_1"),
            CheckConstraint(
                condition=Q(estimated_price__gte=Decimal("0.00")),
                name="order_item_price_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.quantity} x {self.name}"

    @property
    def subtotal(self):
        return self.quantity * self.estimated_price
