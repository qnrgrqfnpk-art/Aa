from __future__ import annotations

import subprocess

MAX_MATCHES = 50


def search_text(pattern: str, path: str = ".") -> str:
    """
    Search for pattern in files under path using grep.
    Returns up to MAX_MATCHES matching lines with file:line context.
    """
    try:
        result = subprocess.run(
            [
                "grep", "-r", "-n", "--include=*.py", "--include=*.md",
                "--include=*.txt", "--include=*.js", "--include=*.ts",
                "-m", str(MAX_MATCHES),
                pattern, path,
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
