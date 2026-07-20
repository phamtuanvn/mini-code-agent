"""Demo runner with sample data."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from config import TASKS_FILE
from services.storage import TaskStorage
from services.task_service import TaskService


def seed_demo_tasks() -> None:
    storage = TaskStorage(TASKS_FILE)
    service = TaskService(storage)
    if service.list_tasks():
        print("Tasks already exist, skip seeding.")
        return

    service.add_task("Learn Ollama basics", "high")
    service.add_task("Try mini code agent", "medium")
    service.add_task("Fix validate_email bug", "low")
    print("Seeded 3 demo tasks.")


if __name__ == "__main__":
    seed_demo_tasks()
