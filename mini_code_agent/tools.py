from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Sequence, Set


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

DEFAULT_IGNORE = (
    ".git/",
    ".git/**",
    "__pycache__/",
    "__pycache__/**",
    "*.py[cod]",
    ".venv/",
    ".venv/**",
    "venv/",
    "venv/**",
    "node_modules/",
    "node_modules/**",
    "data/",
    "data/**",
    "*.egg-info/",
    "*.egg-info/**",
    ".pytest_cache/",
    ".pytest_cache/**",
    ".mypy_cache/",
    ".mypy_cache/**",
    ".DS_Store",
    "*.log",
)


def _load_ignore_file(path: Path) -> List[str]:
    if not path.is_file():
        return []
    patterns: List[str] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append(line)
        # Directory-style: also ignore everything under it
        if line.endswith("/"):
            patterns.append(line + "**")
        elif "/" not in line.rstrip("/") and not line.startswith("*"):
            # bare dir name like "data" → also ignore data/**
            patterns.append(line.rstrip("/") + "/**")
    return patterns


def is_ignored(rel_path: str, ignore_patterns: Sequence[str]) -> bool:
    """Return True if rel_path matches any ignore pattern (gitignore-ish, stdlib)."""
    path = rel_path.replace("\\", "/").lstrip("./")
    parts = path.split("/")

    for pattern in ignore_patterns:
        pat = pattern.replace("\\", "/").strip()
        if not pat:
            continue

        # Absolute-from-root style: "data/**" or "/data"
        if pat.startswith("/"):
            pat = pat[1:]

        if fnmatch.fnmatch(path, pat):
            return True

        # Match any path segment (e.g. __pycache__/ anywhere)
        if pat.endswith("/**"):
            prefix = pat[:-3].rstrip("/")
            if path == prefix or path.startswith(prefix + "/"):
                return True
        if pat.endswith("/"):
            prefix = pat.rstrip("/")
            if path == prefix or path.startswith(prefix + "/"):
                return True

        # Match filename only patterns like *.log against basename
        base = parts[-1] if parts else path
        if fnmatch.fnmatch(base, pat):
            return True

        # Match pattern against any parent segment (e.g. **/__pycache__/**)
        for i in range(len(parts)):
            sub = "/".join(parts[i:])
            if fnmatch.fnmatch(sub, pat):
                return True

    return False


class AgentTools:
    def __init__(
        self,
        root: str | os.PathLike[str],
        allowed_glob: str = "**/*.py",
        ignore_patterns: Sequence[str] | None = None,
        git_tracked_only: bool = False,
        command_timeout_s: int = 60,
        max_output_chars: int = 8000,
    ):
        self.root = Path(root).resolve()
        self.allowed_glob = allowed_glob
        self.command_timeout_s = command_timeout_s
        self.max_output_chars = max_output_chars
        self.git_tracked_only = git_tracked_only

        patterns: List[str] = list(DEFAULT_IGNORE)
        # Prefer .agentignore, then .gitignore
        for name in (".agentignore", ".gitignore"):
            patterns.extend(_load_ignore_file(self.root / name))
        if ignore_patterns:
            patterns.extend(ignore_patterns)
        self.ignore_patterns = patterns

        self._git_tracked: Set[str] | None = None
        if git_tracked_only:
            self._git_tracked = self._load_git_tracked()

    def _load_git_tracked(self) -> Set[str]:
        try:
            proc = subprocess.run(
                ["git", "ls-files", "-z"],
                cwd=str(self.root),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except Exception:
            return set()
        if proc.returncode != 0:
            return set()
        files = [p for p in proc.stdout.split("\0") if p]
        return {_to_posix_rel(Path(p)) for p in files}

    def _resolve_rel(self, rel_path: str) -> Path:
        candidate = (self.root / rel_path).resolve()
        if self.root not in candidate.parents and candidate != self.root:
            raise ValueError(f"Path escapes root: {rel_path}")
        return candidate

    def is_ignored(self, rel_path: str) -> bool:
        return is_ignored(rel_path, self.ignore_patterns)

    def _matches_allowed(self, rel: str) -> bool:
        # pathlib.Path.match("**/*.py") misses root files like main.py
        if fnmatch.fnmatch(rel, self.allowed_glob):
            return True
        if fnmatch.fnmatch(Path(rel).name, self.allowed_glob):
            return True
        try:
            if Path(rel).match(self.allowed_glob):
                return True
        except Exception:
            pass
        # Common case: **/*.py should include *.py at repo root
        if self.allowed_glob == "**/*.py" and rel.endswith(".py"):
            return True
        return False

    def is_allowed(self, rel_path: str) -> bool:
        rel = Path(rel_path).as_posix()
        if self.is_ignored(rel):
            return False
        if self._git_tracked is not None and rel not in self._git_tracked:
            return False
        return self._matches_allowed(rel)

    def list_files(self) -> List[str]:
        matches = sorted(self.root.glob(self.allowed_glob))
        out: List[str] = []
        for p in matches:
            if not p.is_file():
                continue
            rel = _to_posix_rel(p.relative_to(self.root))
            if self.is_allowed(rel):
                out.append(rel)
        return out

    def read_file(self, rel_path: str) -> ToolResult:
        if not self.is_allowed(rel_path):
            return ToolResult(
                ok=False,
                data=f"Not allowed (glob/ignore/git filter): {rel_path}",
            )
        p = self._resolve_rel(rel_path)
        if not p.exists():
            return ToolResult(ok=False, data=f"File not found: {rel_path}")
        if not p.is_file():
            return ToolResult(ok=False, data=f"Not a file: {rel_path}")
        content = p.read_text(encoding="utf-8", errors="replace")
        return ToolResult(ok=True, data=content)

    def write_file(self, rel_path: str, content: str) -> ToolResult:
        # Allow writing new files that match glob and are not ignored,
        # even if not yet git-tracked (so agent can create files).
        rel = Path(rel_path).as_posix()
        if self.is_ignored(rel) or not self._matches_allowed(rel):
            return ToolResult(
                ok=False,
                data=f"Not allowed (glob/ignore filter): {rel_path}",
            )
        if self._git_tracked is not None and rel not in self._git_tracked:
            # Creating a new tracked-style file is OK for edits of known code;
            # block only if it's outside git AND looks like ignored data.
            # Still allow write to new .py that matches glob.
            pass
        p = self._resolve_rel(rel_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        # Always write LF so Windows does not inject CRLF (^M) into diffs.
        normalized = content.replace("\r\n", "\n").replace("\r", "\n")
        with p.open("w", encoding="utf-8", newline="\n") as f:
            f.write(normalized)
        return ToolResult(ok=True, data=f"Wrote {rel_path} ({len(normalized)} chars)")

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
