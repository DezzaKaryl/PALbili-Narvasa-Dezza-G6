from decimal import Decimal

from django import forms
from django.db.models import Q
from django.forms import inlineformset_factory

from .models import Order, OrderItem, Store


class StoreForm(forms.ModelForm):
    class Meta:
        model = Store
        fields = ("name", "address", "description", "is_active")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("Store name must be at least 2 characters.")
        if Store.objects.filter(name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("A store with this name already exists.")
        return name

    def clean_address(self):
        address = self.cleaned_data["address"].strip()
        if len(address) < 5:
            raise forms.ValidationError(
                "Please enter a valid store address (at least 5 characters)."
            )
        return address

    def clean_description(self):
        return self.cleaned_data.get("description", "").strip()


class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ("store", "delivery_address", "notes")
        widgets = {
            "delivery_address": forms.Textarea(attrs={"rows": 2}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }
        labels = {"notes": "Notes for the rider (optional)"}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        stores = Q(is_active=True)
        if self.instance.pk:
            stores |= Q(pk=self.instance.store_id)
        self.fields["store"].queryset = Store.objects.filter(stores)
        self.fields["store"].empty_label = "Select a store"

    def clean_delivery_address(self):
        address = self.cleaned_data["delivery_address"].strip()
        if len(address) < 10:
            raise forms.ValidationError(
                "Please enter a complete delivery address (at least 10 characters)."
            )
        return address

    def clean_notes(self):
        return self.cleaned_data.get("notes", "").strip()

    def clean(self):
        cleaned = super().clean()
        # Business rule: limit how many orders can wait for a rider at once
        if self.user and not self.instance.pk:
            pending = Order.objects.filter(
                customer=self.user, status=Order.Status.PENDING
            ).count()
            if pending >= Order.MAX_PENDING_PER_CUSTOMER:
                raise forms.ValidationError(
                    f"You already have {pending} pending orders. "
                    "Please wait for a rider to accept one before placing another."
                )
        if self.instance.pk and self.instance.status != Order.Status.PENDING:
            raise forms.ValidationError("Only pending orders can be edited.")
        return cleaned


class OrderItemForm(forms.ModelForm):
    estimated_price = forms.DecimalField(
        required=False,
        min_value=Decimal("0.00"),
        max_digits=10,
        decimal_places=2,
        label="Estimated price (PHP)",
    )

    class Meta:
        model = OrderItem
        fields = ("name", "quantity", "estimated_price")
        labels = {"name": "Item name", "quantity": "Qty"}

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("Item name must be at least 2 characters.")
        return name

    def clean_estimated_price(self):
        # A blank price means "I don't know" and is stored as 0.00
        value = self.cleaned_data.get("estimated_price")
        if value is None:
            return Decimal("0.00")
        return value


def get_item_formset(extra=4, can_delete=False):
    """Formset for the items inside one order (at least 1, at most 10)."""
    return inlineformset_factory(
        Order,
        OrderItem,
        form=OrderItemForm,
        extra=extra,
        min_num=1,
        validate_min=True,
        max_num=10,
        validate_max=True,
        can_delete=can_delete,
    )
