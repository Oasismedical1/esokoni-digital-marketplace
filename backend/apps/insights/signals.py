"""Counts saves and enquiries as they happen (no change needed in those apps)."""
from django.db.models.signals import post_save
from django.dispatch import receiver

from .services import bump


@receiver(post_save, sender="favourites.Favourite")
def _saved(sender, instance, created, **kwargs):
    if created:
        bump(instance.listing_id, "saves")


@receiver(post_save, sender="inquiries.Inquiry")
def _enquiry(sender, instance, created, **kwargs):
    if created:
        bump(instance.listing_id, "inquiries")
