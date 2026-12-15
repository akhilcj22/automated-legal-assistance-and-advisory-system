"""Strict image decoding and private evidence storage helpers."""
import base64
import binascii
import uuid
import os
from pathlib import Path


IMAGE_TYPES = (
    (b"\x89PNG\r\n\x1a\n", "png", "image/png"),
    (b"\xff\xd8\xff", "jpg", "image/jpeg"),
)


def detect_image_type(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    raise ValueError("Unsupported or invalid image format")


def decode_evidence_image(encoded, max_bytes):
    if not isinstance(encoded, str) or not encoded:
        raise ValueError("Image data is required")
    if len(encoded) > ((max_bytes + 2) // 3) * 4:
        raise ValueError("Image exceeds the maximum allowed size")
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Image data must be valid base64") from exc
    if not image_bytes or len(image_bytes) > max_bytes:
        raise ValueError("Image exceeds the maximum allowed size")
    extension, mime_type = detect_image_type(image_bytes)
    return image_bytes, extension, mime_type


def store_evidence_image(encoded, directory, max_bytes):
    image_bytes, extension, _ = decode_evidence_image(encoded, max_bytes)
    storage_dir = Path(directory)
    storage_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(storage_dir, 0o700)
    except OSError:
        pass
    filename = f"{uuid.uuid4().hex}.{extension}"
    destination = storage_dir / filename
    with destination.open("xb") as image_file:
        image_file.write(image_bytes)
    try:
        os.chmod(destination, 0o600)
    except OSError:
        pass
    return filename
