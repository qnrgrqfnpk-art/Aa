from __future__ import annotations

import os
import subprocess
import tempfile


_SUFFIX = {"python": ".py", "bash": ".sh", "javascript": ".js"}
_CMD = {"python": ["python3"], "bash": ["bash"], "javascript": ["node"]}
_TIMEOUT = 30

# Allowlist: only non-secret environment variables are passed to subprocesses.
# A blocklist can never be made complete; an allowlist cannot leak secrets.
# NOTE: No network isolation or memory limits are enforced — see CLAUDE.md
# security warning for the remaining risks.
_SAFE_ENV_KEYS = {
    "PATH", "HOME", "TMPDIR", "TEMP", "TMP",
    "LANG", "LC_ALL", "LC_CTYPE", "USER", "LOGNAME",
    "SHELL", "TERM", "PWD",
}


def execute_code(code: str, language: str) -> str:
    """
    Execute code in a subprocess and return stdout + stderr + exit code.
    Only non-secret environment variables are passed to the subprocess.
    """
    if language not in _SUFFIX:
        return f"Unsupported language '{language}'. Supported: {', '.join(_SUFFIX)}"

    safe_env = {k: v for k, v in os.environ.items() if k in _SAFE_ENV_KEYS}

    suffix = _SUFFIX[language]
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=suffix, delete=False
    ) as fh:
        fh.write(code)
        tmppath = fh.name

    try:
        result = subprocess.run(
            _CMD[language] + [tmppath],
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
            env=safe_env,
        )
        parts: list[str] = []
        if result.stdout.strip():
            parts.append(f"stdout:\n{result.stdout.rstrip()}")
        if result.stderr.strip():
            parts.append(f"stderr:\n{result.stderr.rstrip()}")
        parts.append(f"exit_code: {result.returncode}")
        return "\n\n".join(parts)
    except subprocess.TimeoutExpired:
        return f"Execution timed out after {_TIMEOUT}s"
    except FileNotFoundError:
        return f"Runtime not found for language '{language}'"
    finally:
        try:
            os.unlink(tmppath)
        except OSError:
            pass
