"""Internal UID masking and redaction helpers.

Ensures raw Astro-COLIBRI UIDs never leak into UI snapshots, session logs,
error payloads, or subprocess command-line arguments.
"""

from __future__ import annotations


def mask_uid(uid: str | None) -> str:
    """Return a masked display string for *uid*, or empty string if unset."""
    if not uid:
        return ""
    cleaned = uid.strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 4:
        return "••••"
    return f"••••{cleaned[-4:]}"


def redact_uid(text: str, uid: str | None) -> str:
    """Replace any occurrence of the raw *uid* inside *text* with ``***``."""
    if not text or not uid:
        return text
    cleaned = uid.strip()
    if not cleaned:
        return text
    return text.replace(cleaned, "***")
