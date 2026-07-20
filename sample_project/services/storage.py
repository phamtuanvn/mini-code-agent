"""JSON file storage."""

import json
from pathlib import Path
from typing import Any, List

from models.task import Task


class TaskStorage:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> List[Task]:
        if not self.path.exists():
            return []
        raw = self.path.read_text(encoding="utf-8")
        if not raw.strip():
            return []
        data = json.loads(raw)
        return [Task.from_dict(item) for item in data]

    def save(self, tasks: List[Task]) -> None:
        payload = [task.to_dict() for task in tasks]
        # BUG: writes pretty JSON but forgets to create parent if deleted mid-run
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def export_summary(self) -> dict[str, Any]:
        tasks = self.load()
        return {
            "total": len(tasks),
            "done": sum(1 for t in tasks if t.done),
            "open": sum(1 for t in tasks if not t.done),
        }
