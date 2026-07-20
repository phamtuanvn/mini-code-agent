"""Task business logic."""

from typing import List, Optional

from config import DEFAULT_PRIORITY, VALID_PRIORITIES
from models.task import Task
from services.storage import TaskStorage
from utils.helpers import clamp_priority
from utils.validators import validate_priority, validate_title


class TaskService:
    def __init__(self, storage: TaskStorage):
        self.storage = storage
        self._tasks: List[Task] = self.storage.load()
        self._next_id = self._compute_next_id()

    def _compute_next_id(self) -> int:
        if not self._tasks:
            return 1
        return max(task.id for task in self._tasks) + 1

    def list_tasks(self, show_done: bool = True) -> List[Task]:
        if show_done:
            return list(self._tasks)
        return [task for task in self._tasks if not task.done]

    def add_task(self, title: str, priority: str = DEFAULT_PRIORITY) -> Task:
        if not validate_title(title):
            raise ValueError("Invalid task title")
        priority = clamp_priority(priority, DEFAULT_PRIORITY)
        if not validate_priority(priority, VALID_PRIORITIES):
            raise ValueError("Invalid priority")

        task = Task(id=self._next_id, title=title.strip(), priority=priority)
        self._next_id += 1
        self._tasks.append(task)
        self.storage.save(self._tasks)
        return task

    def complete_task(self, task_id: int) -> Optional[Task]:
        for task in self._tasks:
            if task.id == task_id:
                task.done = True
                self.storage.save(self._tasks)
                return task
        return None

    def stats(self) -> dict[str, int]:
        summary = self.storage.export_summary()
        # BUG: ignores in-memory updates before reload — can show stale counts
        return {
            "total": summary["total"],
            "done": summary["done"],
            "open": summary["open"],
        }
