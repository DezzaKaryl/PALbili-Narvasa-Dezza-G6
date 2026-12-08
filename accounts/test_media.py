from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import User


class ProfilePhotoStorageTests(TestCase):
    def test_uploaded_photo_is_served_to_its_owner(self):
        owner = User.objects.create_user("photo_owner", "photo@test.com", "StrongPass!234")
        png = BytesIO()
        Image.new("RGB", (4, 4), "red").save(png, "PNG")

        self.client.force_login(owner)
        self.client.post(reverse("profile_edit"), {
            "first_name": "Photo", "last_name": "Owner", "email": owner.email,
            "profile_photo": SimpleUploadedFile("me.png", png.getvalue(), content_type="image/png"),
        })
        owner.refresh_from_db()
        response = self.client.get(owner.profile_photo.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, png.getvalue())
