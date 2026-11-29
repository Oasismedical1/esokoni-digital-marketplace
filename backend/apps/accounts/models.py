from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

class ESOKONIUserManager(UserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(email, password, **extra_fields)

class User(AbstractUser):
    ACCOUNT_TYPES = [
        ("individual", "Individual"),
        ("business", "Business"),
        ("agent", "Agent"),
        ("dealer", "Dealer"),
    ]
    username = None
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    account_type = models.CharField(max_length=20, choices=ACCOUNT_TYPES, default="individual")
    phone_number = models.CharField(max_length=30, blank=True, db_index=True)
    phone_verified = models.BooleanField(default=False)
    email_verified = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]
    objects = ESOKONIUserManager()

    def __str__(self):
        return self.email

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

class UserProfile(models.Model):
    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, related_name="esokoni_profile")
    display_name = models.CharField(max_length=160, blank=True)
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to="profiles/avatars/", blank=True, null=True)
    country = models.CharField(max_length=2, default="UG")
    district = models.CharField(max_length=100, blank=True)
    # Stage 4 completion - seller identity
    CONTACT_CHOICES = [("phone_whatsapp", "Phone and WhatsApp"), ("phone", "Phone calls only"),
                       ("whatsapp", "WhatsApp only"), ("in_app", "ESOKONI messages only")]
    whatsapp_number = models.CharField(max_length=30, blank=True, default="")
    preferred_contact = models.CharField(max_length=20, choices=CONTACT_CHOICES, default="phone_whatsapp")
    location_district = models.ForeignKey("locations.District", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    location_town = models.ForeignKey("locations.Town", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    location_locality = models.ForeignKey("locations.Locality", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    areas_of_operation = models.CharField(max_length=255, blank=True, default="", help_text="Agents/dealers: districts or towns served")
    # Buyer experience - interests used for the "recommended for you" section
    preferred_categories = models.ManyToManyField("categories.Category", blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or self.user.full_name or self.user.email
