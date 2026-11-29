import uuid

from django.conf import settings
from django.db import models


class SellerHandle(models.Model):
    """Public, unguessable id for a seller's profile page (/sellers/<public_id>), so people
    cannot be listed one by one by counting account numbers. Created on demand."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seller_handle")
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.public_id)


def public_id_for(user):
    handle = getattr(user, "seller_handle", None)
    if handle is None:
        handle, _ = SellerHandle.objects.get_or_create(user=user)
        user.seller_handle = handle
    return handle.public_id
