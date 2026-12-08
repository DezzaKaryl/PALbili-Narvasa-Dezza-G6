from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from orders.models import Order, OrderItem, Store

PASSWORD = "PALbili#2026"


class Command(BaseCommand):
    help = "Creates one test account per role and sample orders (safe to run more than once)."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_stores", stdout=self.stdout)

        def user(username, first, last, role, **extra):
            account, _ = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first, "last_name": last, "role": role,
                          "email": f"{username}@palbili.test", **extra},
            )
            account.set_password(PASSWORD)
            account.is_active = True
            account.save()
            return account

        user("demo_admin", "Demo", "Admin", User.Role.ADMIN, is_staff=True, is_superuser=True)
        customer = user("demo_customer", "Maria", "Santos", User.Role.CUSTOMER,
                        address="45 Osmena Boulevard, Cebu City", contact_number="09171234567")
        rider = user("demo_rider", "Juan", "Reyes", User.Role.RIDER, contact_number="09181234567")

        if Order.objects.filter(customer=customer).exists():
            self.stdout.write("Sample orders already exist.")
        else:
            stores = list(Store.objects.filter(is_active=True)[:4])
            samples = [
                (Order.Status.PENDING, None, [("Notebook", 3, "45.00"), ("Ballpen", 5, "12.00")]),
                (Order.Status.PENDING, None, [("Alcohol 500ml", 1, "85.00")]),
                (Order.Status.ACCEPTED, rider, [("Phone charger", 1, "250.00")]),
                (Order.Status.DELIVERED, rider, [("Bond paper ream", 2, "230.00")]),
            ]
            for index, (status, assigned, items) in enumerate(samples):
                order = Order.objects.create(
                    customer=customer, rider=assigned, status=status,
                    store=stores[index % len(stores)], delivery_address=customer.address,
                )
                for name, quantity, price in items:
                    OrderItem.objects.create(order=order, name=name, quantity=quantity,
                                             estimated_price=Decimal(price))
        self.stdout.write(self.style.SUCCESS(f"Demo data ready. Password for demo accounts: {PASSWORD}"))
