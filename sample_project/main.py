"""Simple CLI commands."""

import argparse
import sys
from pathlib import Path

# Allow running as script from project root
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import TASKS_FILE
from models.user import User
from services.storage import TaskStorage
from services.task_service import TaskService
from utils.helpers import format_task_line
from utils.validators import validate_email


def build_service() -> TaskService:
    return TaskService(TaskStorage(TASKS_FILE))


def cmd_list(args: argparse.Namespace) -> int:
    service = build_service()
    tasks = service.list_tasks(show_done=not args.open_only)
    if not tasks:
        print("No tasks.")
        return 0
    for task in tasks:
        print(format_task_line(task.id, task.title, task.done, task.priority))
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    service = build_service()
    try:
        task = service.add_task(args.title, args.priority)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1
    print(f"Added task #{task.id}: {task.title}")
    return 0


def cmd_done(args: argparse.Namespace) -> int:
    service = build_service()
    task = service.complete_task(args.id)
    if task is None:
        print(f"Task #{args.id} not found")
        return 1
    print(f"Completed task #{task.id}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    service = build_service()
    stats = service.stats()
    print(f"Total: {stats['total']} | Done: {stats['done']} | Open: {stats['open']}")
    return 0


def cmd_user(args: argparse.Namespace) -> int:
    if not validate_email(args.email):
        print("Invalid email")
        return 1
    user = User(name=args.name, email=args.email)
    print(user.display())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sample todo CLI for agent testing")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List tasks")
    p_list.add_argument("--open-only", action="store_true")
    p_list.set_defaults(func=cmd_list)

    p_add = sub.add_parser("add", help="Add task")
    p_add.add_argument("title")
    p_add.add_argument("--priority", default="medium", choices=["low", "medium", "high"])
    p_add.set_defaults(func=cmd_add)

    p_done = sub.add_parser("done", help="Mark task done")
    p_done.add_argument("id", type=int)
    p_done.set_defaults(func=cmd_done)

    p_stats = sub.add_parser("stats", help="Show stats")
    p_stats.set_defaults(func=cmd_stats)

    p_user = sub.add_parser("user", help="Show user info")
    p_user.add_argument("name")
    p_user.add_argument("email")
    p_user.set_defaults(func=cmd_user)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
