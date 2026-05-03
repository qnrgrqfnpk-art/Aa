from __future__ import annotations

import os
import subprocess

MAX_MATCHES = 50


def _project_root() -> str:
    return os.path.realpath(".")


def search_text(pattern: str, path: str = ".") -> str:
    """
    Search for pattern in files under path using grep.
    Path is confined to the project root to prevent filesystem enumeration.
    Returns up to MAX_MATCHES matching lines with file:line context.
    """
    root = _project_root()
    resolved_path = os.path.realpath(path)
    if resolved_path != root and not resolved_path.startswith(root + os.sep):
        return f"Access denied: '{path}' resolves outside the project root"

    try:
        result = subprocess.run(
            [
                "grep", "-r", "-n", "--include=*.py", "--include=*.md",
                "--include=*.txt", "--include=*.js", "--include=*.ts",
                "-m", str(MAX_MATCHES),
                pattern, resolved_path,
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if result.returncode == 1:
            return f"No matches found for pattern: {pattern}"
        if result.returncode > 1:
            return f"grep error: {result.stderr.strip()}"
        lines = result.stdout.strip().split("\n")
        if len(lines) >= MAX_MATCHES:
            lines.append(f"[results capped at {MAX_MATCHES} matches]")
        return "\n".join(lines)
    except subprocess.TimeoutExpired:
        return "Search timed out"
    except FileNotFoundError:
        return "grep not available on this system"
    except Exception as exc:
        return f"Search error: {exc}"
