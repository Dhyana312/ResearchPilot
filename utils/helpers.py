"""General helper functions for text cleaning, JSON serialization, and formatting."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, List, Optional, Sequence

NOT_STATED = "Not explicitly stated in the paper."


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hex digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(filename: str) -> str:
    """Convert an arbitrary filename into a safe filesystem filename."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", filename.strip())
    cleaned = re.sub(r"\s+", "_", cleaned)
    cleaned = cleaned.strip("._")
    if not cleaned:
        return "document.pdf"
    return cleaned[:180]


def clean_extracted_text(text: str) -> str:
    """Normalize extracted PDF text while preserving paragraph boundaries."""
    if not text:
        return ""
    # Replace null bytes and soft hyphens
    text = text.replace("\x00", "").replace("\u00ad", "")
    # Join hyphenated line breaks like "transfor-\nmers" -> "transformers"
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    # Collapse Windows line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Preserve double newlines, collapse excessive spaces
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def safe_json_dumps(value: Any) -> str:
    """Safely serialize Python objects to JSON string."""
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return json.dumps(str(value), ensure_ascii=False)


def safe_json_loads(raw: Optional[str], default: Any = None) -> Any:
    """Safely parse JSON string with fallback default."""
    if raw is None or raw == "":
        return [] if default is None else default
    if not isinstance(raw, str):
        return raw
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError, ValueError):
        return [] if default is None else default


def extract_json_from_llm(text: str) -> Optional[Any]:
    """Extract JSON object or array from an LLM response that may include markdown fences."""
    if not text:
        return None
    stripped = text.strip()
    # Direct parse first
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    # Look inside fenced code blocks
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", stripped, re.IGNORECASE)
    if fence_match:
        candidate = fence_match.group(1).strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # Fallback: find outermost { ... }
    first_brace = stripped.find("{")
    last_brace = stripped.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidate = stripped[first_brace : last_brace + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
    return None


def truncate_text(text: str, max_chars: int = 240, suffix: str = "...") -> str:
    """Truncate text cleanly at a word boundary."""
    if not text:
        return ""
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= max_chars:
        return compact
    cut = compact[: max(0, max_chars - len(suffix))].rsplit(" ", 1)[0]
    return (cut or compact[: max_chars - len(suffix)]) + suffix


def format_file_size(num_bytes: int) -> str:
    """Format byte size into human-readable string."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def normalize_entity_key(entity_type: str, name: str) -> str:
    """Create a canonical normalized key for knowledge graph deduplication."""
    clean_name = re.sub(r"\s+", " ", (name or "").strip().lower())
    clean_name = re.sub(r"[^a-z0-9\s\-_/\.\+]", "", clean_name)
    return f"{entity_type.strip().lower()}::{clean_name}"


def format_authors_citation(authors: Sequence[str] | str) -> str:
    """Format author list cleanly for citations without inventing missing names."""
    if isinstance(authors, str):
        items = [a.strip() for a in re.split(r"[,;]| and ", authors) if a.strip()]
    else:
        items = [str(a).strip() for a in authors if str(a).strip()]

    if not items:
        return "Unknown Author(s)"
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} & {items[1]}"
    return f"{items[0]} et al."


def mask_secret(secret: str) -> str:
    """Mask an API key for safe display status."""
    if not secret:
        return "Not configured"
    s = secret.strip()
    if len(s) <= 8:
        return "Configured (••••••••)"
    return f"Configured ({s[:4]}••••{s[-4:]})"


def dedupe_preserve_order(items: Sequence[str]) -> List[str]:
    """Deduplicate string list case-insensitively while preserving order."""
    seen = set()
    result: List[str] = []
    for item in items:
        clean = str(item).strip()
        if not clean:
            continue
        key = clean.lower()
        if key not in seen:
            seen.add(key)
            result.append(clean)
    return result
