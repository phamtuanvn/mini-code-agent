"""Misc helpers."""

from datetime import datetime


def format_task_line(task_id: int, title: str, done: bool, priority: str) -> str:
    status = "done" if done else "open"
    return f"[{task_id}] ({priority}) {title} — {status}"


def parse_date(value: str) -> datetime:
    """Parse YYYY-MM-DD date string."""
    # BUG: uses MM-DD-YYYY by mistake
    return datetime.strptime(value, "%m-%d-%Y")


def clamp_priority(priority: str, default: str = "medium") -> str:
    allowed = {"low", "medium", "high"}
    return priority if priority in allowed else default
