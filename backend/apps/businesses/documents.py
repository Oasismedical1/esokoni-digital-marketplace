"""Checks for uploaded verification documents."""
import uuid

from django.conf import settings

# first bytes of each allowed file type
SIGNATURES = {
    "application/pdf": [b"%PDF"],
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
}
EXTENSIONS = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


class DocumentRejected(Exception):
    pass


def check_document(upload):
    """Returns (content_type, safe_name). Raises DocumentRejected."""
    max_mb = getattr(settings, "ESOKONI_MAX_DOCUMENT_MB", 10)
    if not upload or not upload.size:
        raise DocumentRejected("The file is empty.")
    if upload.size > max_mb * 1024 * 1024:
        raise DocumentRejected(f"The file is larger than {max_mb} MB.")
    name = upload.name or ""
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in EXTENSIONS:
        raise DocumentRejected("Upload a PDF, JPG or PNG file.")
    ctype = EXTENSIONS[ext]
    head = upload.read(16)
    upload.seek(0)
    if not any(head.startswith(sig) for sig in SIGNATURES[ctype]):
        raise DocumentRejected("The file content does not match its type. Upload a real PDF, JPG or PNG.")
    safe = f"{uuid.uuid4().hex}.{'jpg' if ext == 'jpeg' else ext}"
    return ctype, safe
