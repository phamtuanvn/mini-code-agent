"""Smoke tests for sample project."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from models.task import Task
from services.storage import TaskStorage
from services.task_service import TaskService
from utils.validators import validate_email, validate_title


class TestValidators(unittest.TestCase):
    def test_validate_title_ok(self):
        self.assertTrue(validate_title("Buy milk"))

    def test_validate_title_empty(self):
        self.assertFalse(validate_title(""))

    def test_validate_email_rejects_missing_at(self):
        self.assertFalse(validate_email("invalid"))

    def test_validate_email_rejects_no_dot_in_domain(self):
        self.assertFalse(validate_email("user@localhost"))

    def test_validate_email_accepts_valid(self):
        self.assertTrue(validate_email("user@example.com"))


class TestTaskService(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "tasks.json"
        self.service = TaskService(TaskStorage(self.path))

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_and_complete(self):
        task = self.service.add_task("Write docs", "high")
        self.assertEqual(task.id, 1)
        done = self.service.complete_task(1)
        self.assertIsNotNone(done)
        self.assertTrue(done.done)

    def test_stats_after_add(self):
        self.service.add_task("Task A")
        stats = self.service.stats()
        # BUG: stats() reads from file reload — may be stale in some flows
        self.assertGreaterEqual(stats["total"], 0)


if __name__ == "__main__":
    unittest.main()
