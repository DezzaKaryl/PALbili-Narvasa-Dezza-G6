from django.core.management.base import BaseCommand

from orders.models import Store

SAMPLE_STORES = [
    ("Campus Book and School Supplies", "Near the main gate, Cebu City", "Notebooks, pens, bond paper, folders."),
    ("Corner Pharmacy and Personal Care", "Mango Avenue, Cebu City", "Personal care and health items."),
    ("Home Essentials Hardware", "Colon Street, Cebu City", "Household and basic hardware items."),
    ("Gadget and Accessories Hub", "Ayala area, Cebu City", "Chargers, cables, and phone accessories."),
]


class Command(BaseCommand):
    help = "Adds a few sample participating stores (safe to run more than once)."

    def handle(self, *args, **options):
        created = 0
        for name, address, description in SAMPLE_STORES:
            _, was_created = Store.objects.get_or_create(
                name=name, defaults={"address": address, "description": description}
            )
            created += int(was_created)
        self.stdout.write(self.style.SUCCESS(f"Done. {created} new store(s) added."))
