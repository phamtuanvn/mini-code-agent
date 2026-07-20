"""Application configuration."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TASKS_FILE = DATA_DIR / "tasks.json"

DEFAULT_PRIORITY = "medium"
VALID_PRIORITIES = ("low", "medium", "high")
