"""Storage for private files (business verification documents, IDs).

Files go to PRIVATE_MEDIA_ROOT, which is outside MEDIA_ROOT and is never served
as a public web address. They can only be downloaded through a view that checks
who is asking."""
import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateFileStorage(FileSystemStorage):
    @property
    def base_location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    @property
    def base_url(self):
        return None  # .url() raises: there is deliberately no public address

    def url(self, name):
        raise ValueError("Private files have no public URL. Use the download endpoint.")


_private = PrivateFileStorage()
_private_live = None


def private_storage():
    """Private R2 bucket on the live server (R2_PRIVATE_BUCKET), the private folder otherwise."""
    global _private_live
    bucket = getattr(settings, "R2_PRIVATE_BUCKET", "")
    if not bucket:
        return _private
    if _private_live is None:
        from storages.backends.s3 import S3Storage

        class PrivateR2Storage(S3Storage):
            def url(self, name, *args, **kwargs):
                raise ValueError("Private files have no public URL. Use the download endpoint.")

        _private_live = PrivateR2Storage(bucket_name=bucket, custom_domain=None, querystring_auth=True,
                                         default_acl=None, file_overwrite=False, object_parameters={})
    return _private_live
