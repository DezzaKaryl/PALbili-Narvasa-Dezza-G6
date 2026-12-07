from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from palbili.urls import custom_500

from .models import Order, OrderItem, Store

User = get_user_model()


def make_order_post_data(store_id, address="123 Colon Street, Cebu City", notes="", items=None):
    """Helper to build valid POST data for OrderForm + inline OrderItem formset."""
    if items is None:
        items = [{"name": "Notebook", "quantity": 2, "estimated_price": "45.00"}]
    data = {
        "store": store_id,
        "delivery_address": address,
        "notes": notes,
        "items-TOTAL_FORMS": str(len(items)),
        "items-INITIAL_FORMS": "0",
        "items-MIN_NUM_FORMS": "1",
        "items-MAX_NUM_FORMS": "10",
    }
    for idx, item in enumerate(items):
        data[f"items-{idx}-name"] = item.get("name", "")
        data[f"items-{idx}-quantity"] = str(item.get("quantity", ""))
        data[f"items-{idx}-estimated_price"] = str(item.get("estimated_price", ""))
    return data


class OrderFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "StrongPass!2026"
        cls.customer1 = User.objects.create_user(
            username="cust1",
            email="cust1@example.com",
            password=cls.password,
            first_name="Ana",
            last_name="Cruz",
            role=User.Role.CUSTOMER,
        )
        cls.customer2 = User.objects.create_user(
            username="cust2",
            email="cust2@example.com",
            password=cls.password,
            first_name="Ben",
            last_name="Santos",
            role=User.Role.CUSTOMER,
        )
        cls.rider1 = User.objects.create_user(
            username="rider1",
            email="rider1@example.com",
            password=cls.password,
            first_name="Carlo",
            last_name="Reyes",
            role=User.Role.RIDER,
        )
        cls.rider2 = User.objects.create_user(
            username="rider2",
            email="rider2@example.com",
            password=cls.password,
            first_name="Dante",
            last_name="Lim",
            role=User.Role.RIDER,
        )
        cls.admin = User.objects.create_user(
            username="admin1",
            email="admin1@example.com",
            password=cls.password,
            first_name="Elena",
            last_name="Admin",
            role=User.Role.ADMIN,
        )
        cls.active_store = Store.objects.create(
            name="Campus Book Supplies",
            address="Main Gate, Cebu City",
            description="School supplies",
            is_active=True,
        )
        cls.inactive_store = Store.objects.create(
            name="Closed Hardware",
            address="Old Road, Cebu City",
            description="Temporarily closed",
            is_active=False,
        )

    def _create_order(self, customer=None, store=None, status=Order.Status.PENDING, rider=None):
        order = Order.objects.create(
            customer=customer or self.customer1,
            store=store or self.active_store,
            delivery_address="123 Mango Avenue, Cebu City",
            status=status,
            rider=rider,
        )
        OrderItem.objects.create(
            order=order,
            name="Bond Paper",
            quantity=2,
            estimated_price=Decimal("120.00"),
        )
        return order

    # 1. Login required tests
    def test_core_views_require_login(self):
        order = self._create_order()
        protected_urls = [
            reverse("order_list"),
            reverse("order_create"),
            reverse("order_detail", args=[order.pk]),
            reverse("order_edit", args=[order.pk]),
            reverse("order_delete", args=[order.pk]),
            reverse("store_list"),
            reverse("store_create"),
            reverse("delivery_list"),
            reverse("admin_order_list"),
        ]
        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, f"Expected redirect for {url}")
            self.assertIn(reverse("login"), response["Location"])

    # 2. Valid input - create order
    def test_create_order_with_valid_input(self):
        self.client.login(username="cust1", password=self.password)
        post_data = make_order_post_data(
            self.active_store.pk,
            address="456 Gorordo Avenue, Lahug, Cebu City",
            notes="Call upon arrival",
            items=[
                {"name": "Ballpen", "quantity": 3, "estimated_price": "15.00"},
                {"name": "Folder", "quantity": 2, "estimated_price": "25.00"},
            ],
        )
        response = self.client.post(reverse("order_create"), post_data)
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))
        self.assertEqual(order.customer, self.customer1)
        self.assertEqual(order.items.count(), 2)
        self.assertEqual(order.items_total, Decimal("95.00"))
        self.assertEqual(order.total_amount, Decimal("145.00"))

    # 3. Valid input - edit pending order
    def test_edit_pending_order_with_valid_input(self):
        self.client.login(username="cust1", password=self.password)
        order = self._create_order()
        item = order.items.first()
        post_data = {
            "store": self.active_store.pk,
            "delivery_address": "789 Banilad Road, Cebu City",
            "notes": "Leave at guardhouse",
            "items-TOTAL_FORMS": "1",
            "items-INITIAL_FORMS": "1",
            "items-MIN_NUM_FORMS": "1",
            "items-MAX_NUM_FORMS": "10",
            "items-0-id": str(item.pk),
            "items-0-order": str(order.pk),
            "items-0-name": "Updated Bond Paper",
            "items-0-quantity": "4",
            "items-0-estimated_price": "110.00",
        }
        response = self.client.post(reverse("order_edit", args=[order.pk]), post_data)
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.delivery_address, "789 Banilad Road, Cebu City")
        self.assertEqual(order.items.first().name, "Updated Bond Paper")
        self.assertEqual(order.items.first().quantity, 4)

    # 4. Delete requires confirmation (GET does not delete; POST deletes)
    def test_delete_pending_order_uses_post_confirmation(self):
        self.client.login(username="cust1", password=self.password)
        order = self._create_order()

        get_resp = self.client.get(reverse("order_delete", args=[order.pk]))
        self.assertEqual(get_resp.status_code, 200)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

        post_resp = self.client.post(reverse("order_delete", args=[order.pk]))
        self.assertRedirects(post_resp, reverse("order_list"))
        self.assertFalse(Order.objects.filter(pk=order.pk).exists())

    # 5. Invalid input - short address
    def test_create_order_rejects_short_delivery_address(self):
        self.client.login(username="cust1", password=self.password)
        post_data = make_order_post_data(self.active_store.pk, address="Too short")
        response = self.client.post(reverse("order_create"), post_data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)
        self.assertContains(response, "at least 10 characters")

    # 6. Invalid input - no items
    def test_create_order_rejects_zero_items(self):
        self.client.login(username="cust1", password=self.password)
        post_data = make_order_post_data(
            self.active_store.pk,
            items=[{"name": "", "quantity": "", "estimated_price": ""}],
        )
        response = self.client.post(reverse("order_create"), post_data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    # 7. Invalid input - negative price and zero quantity
    def test_create_order_rejects_negative_price_and_zero_quantity(self):
        self.client.login(username="cust1", password=self.password)
        post_data = make_order_post_data(
            self.active_store.pk,
            items=[{"name": "Pencil", "quantity": 0, "estimated_price": "-10.00"}],
        )
        response = self.client.post(reverse("order_create"), post_data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    # 8. Business rule - cannot order from inactive store
    def test_create_order_rejects_inactive_store(self):
        self.client.login(username="cust1", password=self.password)
        post_data = make_order_post_data(self.inactive_store.pk)
        response = self.client.post(reverse("order_create"), post_data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    # 9. Business rule - customer cannot exceed max pending orders
    def test_create_order_enforces_max_pending_orders_per_customer(self):
        for _ in range(Order.MAX_PENDING_PER_CUSTOMER):
            self._create_order(customer=self.customer1)

        self.client.login(username="cust1", password=self.password)
        post_data = make_order_post_data(self.active_store.pk)
        response = self.client.post(reverse("order_create"), post_data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.filter(customer=self.customer1).count(), 3)
        self.assertContains(response, "already have 3 pending orders")

    # 10. Business rule - cannot edit or delete non-pending order
    def test_customer_cannot_edit_or_delete_accepted_order(self):
        order = self._create_order(status=Order.Status.ACCEPTED, rider=self.rider1)
        self.client.login(username="cust1", password=self.password)

        edit_resp = self.client.get(reverse("order_edit", args=[order.pk]))
        self.assertRedirects(edit_resp, reverse("order_detail", args=[order.pk]))

        del_resp = self.client.post(reverse("order_delete", args=[order.pk]))
        self.assertRedirects(del_resp, reverse("order_detail", args=[order.pk]))
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    # 11. IDOR - customer cannot view another customer's order
    def test_customer_cannot_view_another_customers_order(self):
        order = self._create_order(customer=self.customer1)
        self.client.login(username="cust2", password=self.password)
        response = self.client.get(reverse("order_detail", args=[order.pk]))
        self.assertEqual(response.status_code, 403)

    # 12. IDOR - customer cannot edit or delete another customer's order
    def test_customer_cannot_edit_or_delete_another_customers_order(self):
        order = self._create_order(customer=self.customer1)
        self.client.login(username="cust2", password=self.password)

        edit_resp = self.client.get(reverse("order_edit", args=[order.pk]))
        self.assertEqual(edit_resp.status_code, 404)

        del_resp = self.client.post(reverse("order_delete", args=[order.pk]))
        self.assertEqual(del_resp.status_code, 404)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    # 13. Role enforcement in views
    def test_role_based_access_enforced_in_views(self):
        # Rider cannot create a customer order
        self.client.login(username="rider1", password=self.password)
        resp = self.client.get(reverse("order_create"))
        self.assertRedirects(resp, reverse("dashboard"), fetch_redirect_response=False)

        # Customer cannot access rider deliveries, admin orders, or store creation
        self.client.login(username="cust1", password=self.password)
        for url_name in ("delivery_list", "admin_order_list", "store_create"):
            resp = self.client.get(reverse(url_name))
            self.assertRedirects(resp, reverse("dashboard"), fetch_redirect_response=False)

    # 14. Rider lifecycle + POST-only enforcement
    def test_rider_accept_and_advance_order_lifecycle(self):
        order = self._create_order()
        self.client.login(username="rider1", password=self.password)

        # GET on POST-only actions is rejected (405)
        self.assertEqual(
            self.client.get(reverse("delivery_accept", args=[order.pk])).status_code, 405
        )
        self.assertEqual(
            self.client.get(reverse("delivery_advance_status", args=[order.pk])).status_code,
            405,
        )

        # Accept order
        resp = self.client.post(reverse("delivery_accept", args=[order.pk]))
        self.assertRedirects(resp, reverse("order_detail", args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.rider, self.rider1)
        self.assertEqual(order.status, Order.Status.ACCEPTED)

        # Advance through shopping -> out_for_delivery -> delivered
        for expected_status in (
            Order.Status.SHOPPING,
            Order.Status.OUT_FOR_DELIVERY,
            Order.Status.DELIVERED,
        ):
            resp = self.client.post(reverse("delivery_advance_status", args=[order.pk]))
            self.assertRedirects(resp, reverse("order_detail", args=[order.pk]))
            order.refresh_from_db()
            self.assertEqual(order.status, expected_status)

    # 15. Business rule - no double booking / double acceptance by another rider
    def test_rider_cannot_accept_already_accepted_order(self):
        order = self._create_order(status=Order.Status.ACCEPTED, rider=self.rider1)
        self.client.login(username="rider2", password=self.password)

        resp = self.client.post(reverse("delivery_accept", args=[order.pk]))
        self.assertRedirects(resp, reverse("delivery_list"))
        order.refresh_from_db()
        self.assertEqual(order.rider, self.rider1)
        self.assertEqual(order.status, Order.Status.ACCEPTED)

    # 16. IDOR - rider cannot view or advance another rider's assigned delivery
    def test_rider_cannot_view_or_advance_another_riders_order(self):
        order = self._create_order(status=Order.Status.ACCEPTED, rider=self.rider1)
        self.client.login(username="rider2", password=self.password)

        detail_resp = self.client.get(reverse("order_detail", args=[order.pk]))
        self.assertEqual(detail_resp.status_code, 403)

        advance_resp = self.client.post(reverse("delivery_advance_status", args=[order.pk]))
        self.assertEqual(advance_resp.status_code, 404)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.ACCEPTED)

    # 17. Business rule - rider cannot exceed max active deliveries
    def test_rider_cannot_exceed_max_active_deliveries(self):
        for _ in range(Order.MAX_ACTIVE_PER_RIDER):
            self._create_order(status=Order.Status.ACCEPTED, rider=self.rider1)
        extra_pending = self._create_order(status=Order.Status.PENDING)

        self.client.login(username="rider1", password=self.password)
        resp = self.client.post(reverse("delivery_accept", args=[extra_pending.pk]))
        self.assertRedirects(resp, reverse("delivery_list"))
        extra_pending.refresh_from_db()
        self.assertIsNone(extra_pending.rider)
        self.assertEqual(extra_pending.status, Order.Status.PENDING)

    # 18. Store validation & PROTECT foreign key behavior
    def test_admin_store_validation_and_protect_on_delete(self):
        self.client.login(username="admin1", password=self.password)

        # Case-insensitive duplicate store name rejected
        dup_resp = self.client.post(
            reverse("store_create"),
            {"name": "campus book supplies", "address": "Another Street, Cebu", "is_active": True},
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertContains(dup_resp, "already exists")

        # Store with existing order cannot be deleted (PROTECT handled gracefully)
        self._create_order(store=self.active_store)
        del_resp = self.client.post(reverse("store_delete", args=[self.active_store.pk]))
        self.assertRedirects(del_resp, reverse("store_list"))
        self.assertTrue(Store.objects.filter(pk=self.active_store.pk).exists())

        # Store with no orders can be deleted via POST
        unused_del = self.client.post(reverse("store_delete", args=[self.inactive_store.pk]))
        self.assertRedirects(unused_del, reverse("store_list"))
        self.assertFalse(Store.objects.filter(pk=self.inactive_store.pk).exists())

    # 19. Custom 404 & invalid IDs do not crash
    @override_settings(DEBUG=False)
    def test_invalid_ids_and_urls_return_custom_404(self):
        self.client.login(username="cust1", password=self.password)

        missing_order = self.client.get(reverse("order_detail", args=[99999]))
        self.assertEqual(missing_order.status_code, 404)
        self.assertTemplateUsed(missing_order, "404.html")

        bad_url = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(bad_url.status_code, 404)
        self.assertTemplateUsed(bad_url, "404.html")

    # 20. Custom 500 error page renders without traceback
    def test_custom_500_handler_renders_error_page(self):
        request = RequestFactory().get("/")
        response = custom_500(request)
        self.assertEqual(response.status_code, 500)
        self.assertIn(b"500 - Something Went Wrong", response.content)
