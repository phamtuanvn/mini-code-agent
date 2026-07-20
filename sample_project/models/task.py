"""Task model."""

from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class Task:
    id: int
    title: str
    done: bool = False
    priority: str = "medium"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Task":
        return cls(
            id=int(data["id"]),
            title=str(data["title"]),
            done=bool(data.get("done", False)),
            priority=str(data.get("priority", "medium")),
        )
