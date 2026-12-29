"""Validation utilities for uploaded PDFs and structured inputs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

PDF_MAGIC_BYTES = b"%PDF-"


@dataclass
class ValidationResult:
    """Result of validating an input or uploaded document."""

    is_valid: bool
    error: Optional[str] = None


def validate_pdf_bytes(
    filename: str,
    content: bytes,
    max_size_mb: int = 50,
) -> ValidationResult:
    """Validate uploaded file extension, size, non-emptiness, and PDF signature."""
    if not filename or not filename.lower().endswith(".pdf"):
        return ValidationResult(False, "Only PDF files (.pdf) are supported.")

    if not content or len(content) == 0:
        return ValidationResult(False, "The uploaded file is empty.")

    max_bytes = max_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        size_mb = len(content) / (1024 * 1024)
        return ValidationResult(
            False,
            f"File size ({size_mb:.1f} MB) exceeds the {max_size_mb} MB limit.",
        )

    header = content[:1024]
    if PDF_MAGIC_BYTES not in header:
        return ValidationResult(
            False,
            "Invalid PDF header. The file may be corrupted or renamed from another format.",
        )

    return ValidationResult(True)


def validate_year(year: Optional[int]) -> Optional[int]:
    """Validate a plausible academic publication year."""
    if year is None:
        return None
    try:
        y = int(year)
        if 1900 <= y <= 2035:
            return y
    except (TypeError, ValueError):
        pass
    return None
