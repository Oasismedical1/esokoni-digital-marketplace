from django.db import models


class Country(models.Model):
    """Stage 7: countries ESOKONI can operate in. Uganda first; others added in admin."""
    code = models.CharField(max_length=2, unique=True, help_text="ISO code, e.g. UG")
    name = models.CharField(max_length=100)
    currency = models.CharField(max_length=3, default="UGX")
    phone_prefix = models.CharField(max_length=6, blank=True, help_text="e.g. 256")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "countries"

    def __str__(self):
        return self.name


class Region(models.Model):
    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name="regions")
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        unique_together = ("country", "slug")

    def __str__(self):
        return f"{self.name}, {self.country.name}"


class District(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    region = models.ForeignKey(Region, on_delete=models.SET_NULL, null=True, blank=True, related_name="districts")
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
    def __str__(self):
        return self.name

class Town(models.Model):
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="towns")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140)
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        unique_together = ("district", "slug")
    def __str__(self):
        return f"{self.name}, {self.district.name}"

class Locality(models.Model):
    town = models.ForeignKey(Town, on_delete=models.CASCADE, related_name="localities")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140)
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        unique_together = ("town", "slug")
        verbose_name_plural = "Localities"
    def __str__(self):
        return f"{self.name}, {self.town.name}"
