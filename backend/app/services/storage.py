"""Private local document storage and file validation service."""

import hashlib
import uuid
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

from app.config import get_settings

ALLOWED_MIME_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
}

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


def _detect_mime_from_magic_bytes(content: bytes) -> str | None:
    """Validate file signature using magic bytes rather than trusting filename alone."""
    if content.startswith(b"%PDF-"):
        return "application/pdf"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


async def validate_and_store_upload(file: UploadFile) -> Tuple[str, str, str, int, str]:
    """
    Validate file extension, magic bytes, and size, then persist to private storage.

    Returns:
        Tuple of (invoice_id, stored_filename, validated_mime_type, size_bytes, sha256_hex)
    """
    settings = get_settings()
    original_name = file.filename or "unnamed"
    suffix = Path(original_name).suffix.lower()

    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{suffix}'. Allowed: PDF, JPG, PNG.",
        )

    content = await file.read()
    size_bytes = len(content)

    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if size_bytes > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    detected_mime = _detect_mime_from_magic_bytes(content)
    if not detected_mime or detected_mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match a valid PDF, JPEG, or PNG signature.",
        )

    sha256_hex = hashlib.sha256(content).hexdigest()
    invoice_id = str(uuid.uuid4())
    ext = ALLOWED_MIME_TYPES[detected_mime]
    stored_filename = f"{invoice_id}{ext}"

    storage_dir = settings.storage_path
    storage_dir.mkdir(parents=True, exist_ok=True)
    target_path = storage_dir / stored_filename
    target_path.write_bytes(content)

    return invoice_id, stored_filename, detected_mime, size_bytes, sha256_hex


def get_private_document_path(stored_filename: str) -> Path:
    """Resolve stored document path safely inside private storage directory."""
    settings = get_settings()
    storage_dir = settings.storage_path
    candidate = (storage_dir / stored_filename).resolve()
    if storage_dir not in candidate.parents and candidate != storage_dir:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file path.")
    if not candidate.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found.")
    return candidate
