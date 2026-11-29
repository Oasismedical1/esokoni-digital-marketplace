"""Photo handling: check, auto-rotate, shrink, re-encode as JPEG and strip
EXIF data (phone photos carry the GPS position of the seller's home)."""
import io
import os
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}


class ImageRejected(Exception):
    pass


def _limits():
    return (
        getattr(settings, "ESOKONI_MAX_UPLOAD_MB", 8),
        getattr(settings, "ESOKONI_IMAGE_MAX_PX", 1600),
        getattr(settings, "ESOKONI_THUMB_MAX_PX", 400),
    )


def _encode(img, max_px, quality):
    copy = img.copy()
    copy.thumbnail((max_px, max_px))
    buf = io.BytesIO()
    copy.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def process_upload(upload):
    """Returns (main ContentFile, thumbnail ContentFile). Raises ImageRejected."""
    max_mb, max_px, thumb_px = _limits()
    if upload.size and upload.size > max_mb * 1024 * 1024:
        raise ImageRejected(f"Photo is larger than {max_mb} MB.")
    try:
        img = Image.open(upload)
        fmt = img.format
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImageRejected("File is not a readable photo.")
    if fmt not in ALLOWED_FORMATS:
        raise ImageRejected("Use a JPEG, PNG or WebP photo.")
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB",):
        background = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            background.paste(rgba, mask=rgba.split()[-1])
            img = background
        else:
            img = img.convert("RGB")
    stem = uuid.uuid4().hex
    main = ContentFile(_encode(img, max_px, 82), name=f"{stem}.jpg")
    thumb = ContentFile(_encode(img, thumb_px, 75), name=f"{stem}_t.jpg")
    return main, thumb


def photo_hash(field_file):
    """64-bit 'average hash' of a photo: near-identical pictures get the same value."""
    try:
        field_file.open("rb")
        with Image.open(field_file) as im:
            small = im.convert("L").resize((8, 8))
            px = list(small.getdata())
        field_file.close()
    except Exception:
        return ""
    avg = sum(px) / len(px)
    bits = "".join("1" if p >= avg else "0" for p in px)
    return f"{int(bits, 2):016x}"


def delete_files(photo):
    for f in (photo.image, photo.thumbnail):
        try:
            if f and f.name:
                f.storage.delete(f.name)
        except Exception:
            pass
