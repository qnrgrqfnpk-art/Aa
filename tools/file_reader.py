from __future__ import annotations

import os

MAX_BYTES = 80_000  # ~20k tokens; keeps context manageable


def _project_root() -> str:
    return os.path.realpath(".")


def read_file(path: str) -> str:
    """Read a file within the project root, truncating if it exceeds MAX_BYTES."""
    resolved = os.path.realpath(path)
    root = _project_root()

    # Enforce project-root boundary — defeat path traversal and symlink attacks
    if resolved != root and not resolved.startswith(root + os.sep):
        return f"Access denied: '{path}' resolves outside the project root"

    if not os.path.exists(resolved):
        return f"File not found: {path}"
    if os.path.isdir(resolved):
        return f"Path is a directory, not a file: {path}"

    try:
        with open(resolved, "r", encoding="utf-8", errors="replace") as fh:
            content = fh.read(MAX_BYTES + 1)
        truncated = len(content) > MAX_BYTES
        if truncated:
            content = content[:MAX_BYTES]
        result = f"=== {path} ===\n{content}"
        if truncated:
            result += f"\n[... truncated at {MAX_BYTES} bytes ...]"
        return result
    except PermissionError:
        return f"Permission denied: {path}"
    except Exception as exc:
        return f"Error reading {path}: {exc}"
