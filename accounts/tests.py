from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountStandardFeaturesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "StrongPass!2026"
        cls.customer = User.objects.create_user(
            username="cust_std",
            email="cust_std@example.com",
            password=cls.password,
            first_name="Maria",
            last_name="Clara",
            role=User.Role.CUSTOMER,
        )
        cls.rider = User.objects.create_user(
            username="rider_std",
            email="rider_std@example.com",
            password=cls.password,
            first_name="Juan",
            last_name="DelaCruz",
            role=User.Role.RIDER,
        )
        cls.admin = User.objects.create_user(
            username="admin_std",
            email="admin_std@example.com",
            password=cls.password,
            first_name="Admin",
            last_name="User",
            role=User.Role.ADMIN,
        )

    def test_registration_valid_and_duplicate_email_rejected(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newcustomer",
                "first_name": "Liza",
                "last_name": "Ramos",
                "email": "Liza@Example.com",
                "contact_number": "09171234567",
                "role": "customer",
                "password1": "SafePassword!99",
                "password2": "SafePassword!99",
            },
        )
        self.assertRedirects(response, reverse("login"))
        created = User.objects.get(username="newcustomer")
        self.assertEqual(created.email, "liza@example.com")
        self.assertEqual(created.role, User.Role.CUSTOMER)

        # Duplicate email rejected (case-insensitive)
        dup_resp = self.client.post(
            reverse("register"),
            {
                "username": "anotheruser",
                "first_name": "Other",
                "last_name": "Person",
                "email": "LIZA@example.com",
                "contact_number": "09179999999",
                "role": "customer",
                "password1": "SafePassword!99",
                "password2": "SafePassword!99",
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="anotheruser").exists())

    def test_registration_cannot_self_assign_admin_role(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "wannabeadmin",
                "first_name": "Sneaky",
                "last_name": "User",
                "email": "sneaky@example.com",
                "role": "admin",
                "password1": "SafePassword!99",
                "password2": "SafePassword!99",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="wannabeadmin").exists())

    def test_login_and_logout_flow(self):
        bad_login = self.client.post(
            reverse("login"), {"username": "cust_std", "password": "wrongpassword"}
        )
        self.assertEqual(bad_login.status_code, 200)
        self.assertContains(bad_login, "Invalid username or password")

        good_login = self.client.post(
            reverse("login"), {"username": "cust_std", "password": self.password}
        )
        self.assertEqual(good_login.status_code, 302)

        logout_resp = self.client.post(reverse("logout"))
        self.assertRedirects(logout_resp, reverse("login"))

    def test_role_based_dashboards_route_and_restrict_access(self):
        # Customer sees customer dashboard, blocked from rider & admin dashboards
        self.client.login(username="cust_std", password=self.password)
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("customer_dashboard"))
        self.assertEqual(self.client.get(reverse("rider_dashboard")).status_code, 302)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 302)

        # Rider sees rider dashboard, blocked from customer & admin dashboards
        self.client.login(username="rider_std", password=self.password)
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("rider_dashboard"))
        self.assertEqual(self.client.get(reverse("customer_dashboard")).status_code, 302)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 302)

        # Admin sees admin dashboard, blocked from customer & rider dashboards
        self.client.login(username="admin_std", password=self.password)
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("admin_dashboard"))
        self.assertEqual(self.client.get(reverse("customer_dashboard")).status_code, 302)
        self.assertEqual(self.client.get(reverse("rider_dashboard")).status_code, 302)

    def test_profile_view_and_edit_validation(self):
        # Login required
        self.assertEqual(self.client.get(reverse("profile")).status_code, 302)
        self.assertEqual(self.client.get(reverse("profile_edit")).status_code, 302)

        self.client.login(username="cust_std", password=self.password)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)

        # Valid update
        resp = self.client.post(
            reverse("profile_edit"),
            {
                "first_name": "Maria",
                "last_name": "Updated",
                "email": "cust_std@example.com",
                "contact_number": "+63 917 555 1234",
                "address": "Cebu City",
            },
        )
        self.assertRedirects(resp, reverse("profile"))
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.last_name, "Updated")

        # Invalid contact number rejected
        bad_contact = self.client.post(
            reverse("profile_edit"),
            {
                "first_name": "Maria",
                "last_name": "Updated",
                "email": "cust_std@example.com",
                "contact_number": "not-a-phone!",
                "address": "Cebu City",
            },
        )
        self.assertEqual(bad_contact.status_code, 200)

        # Duplicate email used by another user rejected
        dup_email = self.client.post(
            reverse("profile_edit"),
            {
                "first_name": "Maria",
                "last_name": "Updated",
                "email": "rider_std@example.com",
                "contact_number": "09171234567",
                "address": "Cebu City",
            },
        )
        self.assertEqual(dup_email.status_code, 200)

    def test_admin_user_management_and_self_protection(self):
        # Non-admin blocked
        self.client.login(username="cust_std", password=self.password)
        self.assertEqual(self.client.get(reverse("admin_user_list")).status_code, 302)

        # Admin can update another user
        self.client.login(username="admin_std", password=self.password)
        resp = self.client.post(
            reverse("admin_user_edit", args=[self.rider.pk]),
            {"role": User.Role.RIDER, "is_active": False},
        )
        self.assertRedirects(resp, reverse("admin_user_list"))
        self.rider.refresh_from_db()
        self.assertFalse(self.rider.is_active)

        # Admin cannot demote or deactivate themselves
        self_resp = self.client.post(
            reverse("admin_user_edit", args=[self.admin.pk]),
            {"role": User.Role.CUSTOMER, "is_active": False},
        )
        self.assertEqual(self_resp.status_code, 200)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, User.Role.ADMIN)
        self.assertTrue(self.admin.is_active)
