"""Input validation helpers."""

import re


def validate_email(email: str) -> bool:
    """Return True if email looks valid."""
    if not email or "@" not in email:
        return False
    # BUG: accepts invalid emails like "a@b" — missing TLD check
    pattern = r"^[^@]+@[^@]+$"
    return re.match(pattern, email) is not None


def validate_title(title: str) -> bool:
    """Title must be non-empty and at most 100 chars."""
    if not title:
        return False
    return len(title.strip()) <= 100


def validate_priority(priority: str, allowed: tuple[str, ...]) -> bool:
    return priority in allowed
