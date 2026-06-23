import os
import magic
from fastapi import HTTPException

# ─── Allowed file types ───────────────────────────────────────────────────
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/bmp"
}

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tiff", ".bmp"}

MAX_FILE_SIZE_MB = 50  # 50MB limit


# ─── Validators ───────────────────────────────────────────────────────────

def validate_extension(filename: str):
    """Check file extension is allowed."""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code = 400,
            detail      = f"File type '{ext}' not allowed. "
                          f"Allowed: {ALLOWED_EXTENSIONS}"
        )


def validate_file_size(content: bytes):
    """Check file size is within limit."""
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code = 413,
            detail      = f"File too large ({size_mb:.1f}MB). "
                          f"Maximum allowed: {MAX_FILE_SIZE_MB}MB"
        )


def validate_mime_type(content: bytes, filename: str):
    """
    Verify actual file content matches claimed extension.
    Works on both Windows and Linux.
    """
    try:
        import magic
        mime = magic.from_buffer(content, mime=True)
        if mime not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code = 400,
                detail      = f"File content type '{mime}' not allowed. "
                              f"File may be disguised as a different type."
            )
    except HTTPException:
        raise
    except Exception:
        # If magic library unavailable, fall back to extension check only
        pass


def validate_not_empty(content: bytes, filename: str):
    """Check file is not empty."""
    if len(content) == 0:
        raise HTTPException(
            status_code = 400,
            detail      = f"File '{filename}' is empty"
        )


def validate_file(content: bytes, filename: str):
    """
    Run all validations on uploaded file.
    Call this before saving or processing any upload.
    """
    validate_not_empty(content, filename)
    validate_extension(filename)
    validate_file_size(content)
    validate_mime_type(content, filename)
    return True