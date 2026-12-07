from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User

MAX_PROFILE_PHOTO_SIZE = 5 * 1024 * 1024  # 5 MB


class RegistrationForm(UserCreationForm):
    first_name = forms.CharField(required=True, max_length=150)
    last_name = forms.CharField(required=True, max_length=150)
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(
        choices=[(User.Role.CUSTOMER, "Customer"), (User.Role.RIDER, "Rider")]
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "contact_number", "role")

    def clean_first_name(self):
        name = self.cleaned_data["first_name"].strip()
        if not name:
            raise forms.ValidationError("First name is required.")
        return name

    def clean_last_name(self):
        name = self.cleaned_data["last_name"].strip()
        if not name:
            raise forms.ValidationError("Last name is required.")
        return name

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def clean_contact_number(self):
        return self.cleaned_data.get("contact_number", "").strip()


class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(required=True, max_length=150)
    last_name = forms.CharField(required=True, max_length=150)
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "contact_number", "address", "profile_photo")

    def clean_first_name(self):
        name = self.cleaned_data["first_name"].strip()
        if not name:
            raise forms.ValidationError("First name is required.")
        return name

    def clean_last_name(self):
        name = self.cleaned_data["last_name"].strip()
        if not name:
            raise forms.ValidationError("Last name is required.")
        return name

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This email is used by another account.")
        return email

    def clean_contact_number(self):
        return self.cleaned_data.get("contact_number", "").strip()

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")
        if photo and hasattr(photo, "size") and photo.size > MAX_PROFILE_PHOTO_SIZE:
            raise forms.ValidationError("Profile photo must be 5 MB or smaller.")
        return photo


class AdminUserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("role", "is_active")

    def __init__(self, *args, acting_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.acting_user = acting_user

    def clean(self):
        cleaned = super().clean()
        if self.acting_user and self.instance.pk == self.acting_user.pk:
            if cleaned.get("role") != User.Role.ADMIN:
                raise forms.ValidationError("You cannot remove your own Administrator role.")
            if not cleaned.get("is_active", True):
                raise forms.ValidationError("You cannot deactivate your own account.")
        return cleaned
