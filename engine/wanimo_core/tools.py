"""Bounded workspace tools for Wanimo's coding agent.

No arbitrary shell endpoint is exposed. Test commands are fixed allow-listed
argument vectors and execute with a timeout inside a configured workspace.
For production, run this module in a disposable container with resource limits.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

MAX_READ_BYTES = 256_000
MAX_OUTPUT_CHARS = 20_000
DEFAULT_TIMEOUT = 60
ALLOWED_TEST_COMMANDS = {
    "pytest": ["python", "-m", "pytest", "-q"],
    "python_compile": ["python", "-m", "compileall", "-q", "."],
}


class ToolError(ValueError):
    pass


class WorkspaceTools:
    def __init__(self, workspace: str | Path, timeout: int = DEFAULT_TIMEOUT):
        self.root = Path(workspace).resolve()
        self.timeout = max(1, min(timeout, 120))
        if not self.root.is_dir():
            raise ToolError("workspace must be an existing directory")

    def _path(self, relative: str) -> Path:
        if not relative or Path(relative).is_absolute():
            raise ToolError("path must be a non-empty relative path")
        raw = self.root / relative
        current = self.root
        for part in Path(relative).parts:
            if part in {"", "."}:
                continue
            if part == "..":
                raise ToolError("path escapes workspace")
            current = current / part
            if current.is_symlink():
                raise ToolError("symlinks are not allowed")
        candidate = raw.resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise ToolError("path escapes workspace") from exc
        if candidate == self.root:
            raise ToolError("workspace root is not a file")
        return candidate

    def list_files(self, relative: str = ".", limit: int = 200) -> list[str]:
        if not 1 <= limit <= 500:
            raise ToolError("limit must be between 1 and 500")
        base = self.root if relative == "." else self._path(relative)
        if not base.is_dir():
            raise ToolError("path is not a directory")
        output = []
        for item in sorted(base.iterdir(), key=lambda p: p.name.lower()):
            if item.is_symlink():
                continue
            output.append(item.relative_to(self.root).as_posix() + ("/" if item.is_dir() else ""))
            if len(output) >= limit:
                break
        return output

    def read_file(self, relative: str) -> dict[str, Any]:
        path = self._path(relative)
        if not path.is_file():
            raise ToolError("file not found")
        size = path.stat().st_size
        if size > MAX_READ_BYTES:
            raise ToolError(f"file exceeds {MAX_READ_BYTES} byte read limit")
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ToolError("file is not UTF-8 text") from exc
        return {"path": relative, "content": content, "size_bytes": size}

    def search_code(self, query: str, limit: int = 50) -> list[dict[str, Any]]:
        if not query.strip() or len(query) > 200:
            raise ToolError("query must contain 1–200 characters")
        if not 1 <= limit <= 100:
            raise ToolError("limit must be between 1 and 100")
        matches = []
        for path in self.root.rglob("*"):
            if len(matches) >= limit:
                break
            if not path.is_file() or path.is_symlink():
                continue
            if any(part in {".git", ".venv", "__pycache__", "node_modules"} for part in path.relative_to(self.root).parts):
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for number, line in enumerate(lines, 1):
                if query.casefold() in line.casefold():
                    matches.append({"path": path.relative_to(self.root).as_posix(), "line": number,
                                    "text": line[:500]})
                    if len(matches) >= limit:
                        break
        return matches

    def run_tests(self, command: str = "pytest") -> dict[str, Any]:
        argv = ALLOWED_TEST_COMMANDS.get(command)
        if argv is None:
            raise ToolError("test command is not allow-listed")
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(self.root),
               "HOME": str(self.root), "CI": "1"}
        try:
            result = subprocess.run(
                argv, cwd=self.root, env=env, capture_output=True, text=True,
                timeout=self.timeout, check=False,
            )
            output = (result.stdout + "\\n" + result.stderr)[-MAX_OUTPUT_CHARS:]
            return {"command": command, "exit_code": result.returncode,
                    "passed": result.returncode == 0, "output": output}
        except subprocess.TimeoutExpired as exc:
            partial = (exc.stdout or "") + (exc.stderr or "")
            if isinstance(partial, bytes):
                partial = partial.decode("utf-8", errors="replace")
            return {"command": command, "exit_code": None, "passed": False,
                    "timed_out": True, "output": partial[-MAX_OUTPUT_CHARS:]}
