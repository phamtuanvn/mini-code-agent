from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    data: str


def _to_posix_rel(path: Path) -> str:
    return path.as_posix()


_BLOCKED_PATTERNS = [
    re.compile(r"\bsudo\b", re.I),
    re.compile(r"\brm\s+-rf\s+[/~]", re.I),
    re.compile(r"\bmkfs\b", re.I),
    re.compile(r"\bdd\s+if=", re.I),
    re.compile(r"\bshutdown\b", re.I),
    re.compile(r"\breboot\b", re.I),
    re.compile(r"\bchmod\s+777\b", re.I),
    re.compile(r">\s*/dev/", re.I),
]


class AgentTools:
    def __init__(
        self,
        root: str | os.PathLike[str],
        allowed_glob: str = "**/*.py",
        command_timeout_s: int = 60,
        max_output_chars: int = 8000,
    ):
        self.root = Path(root).resolve()
        self.allowed_glob = allowed_glob
        self.command_timeout_s = command_timeout_s
        self.max_output_chars = max_output_chars

    def _resolve_rel(self, rel_path: str) -> Path:
        candidate = (self.root / rel_path).resolve()
        if self.root not in candidate.parents and candidate != self.root:
            raise ValueError(f"Path escapes root: {rel_path}")
        return candidate

    def is_allowed(self, rel_path: str) -> bool:
        return Path(Path(rel_path).as_posix()).match(self.allowed_glob)

    def list_files(self) -> List[str]:
        matches = sorted(self.root.glob(self.allowed_glob))
        out: List[str] = []
        for p in matches:
            if p.is_file():
                out.append(_to_posix_rel(p.relative_to(self.root)))
        return out

    def read_file(self, rel_path: str) -> ToolResult:
        if not self.is_allowed(rel_path):
            return ToolResult(ok=False, data=f"Not allowed by allowed_glob: {rel_path}")
        p = self._resolve_rel(rel_path)
        if not p.exists():
            return ToolResult(ok=False, data=f"File not found: {rel_path}")
        if not p.is_file():
            return ToolResult(ok=False, data=f"Not a file: {rel_path}")
        content = p.read_text(encoding="utf-8", errors="replace")
        return ToolResult(ok=True, data=content)

    def write_file(self, rel_path: str, content: str) -> ToolResult:
        if not self.is_allowed(rel_path):
            return ToolResult(ok=False, data=f"Not allowed by allowed_glob: {rel_path}")
        p = self._resolve_rel(rel_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return ToolResult(ok=True, data=f"Wrote {rel_path} ({len(content)} chars)")

    def _is_command_safe(self, command: str) -> str | None:
        cmd = command.strip()
        if not cmd:
            return "Empty command"
        for pattern in _BLOCKED_PATTERNS:
            if pattern.search(cmd):
                return f"Blocked dangerous command pattern: {pattern.pattern}"
        return None

    def run_command(self, command: str) -> ToolResult:
        blocked = self._is_command_safe(command)
        if blocked:
            return ToolResult(ok=False, data=blocked)

        try:
            proc = subprocess.run(
                command,
                shell=True,
                cwd=str(self.root),
                capture_output=True,
                text=True,
                timeout=self.command_timeout_s,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                ok=False,
                data=f"Command timed out after {self.command_timeout_s}s: {command}",
            )
        except Exception as e:
            return ToolResult(ok=False, data=f"Command failed to start: {e}")

        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        combined = ""
        if stdout:
            combined += f"STDOUT:\n{stdout}\n"
        if stderr:
            combined += f"STDERR:\n{stderr}\n"
        combined += f"EXIT_CODE: {proc.returncode}"

        if len(combined) > self.max_output_chars:
            combined = combined[: self.max_output_chars] + "\n...[truncated]"

        return ToolResult(ok=proc.returncode == 0, data=combined)


# Backward-compatible alias
FileTools = AgentTools
