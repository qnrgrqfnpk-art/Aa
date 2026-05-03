from __future__ import annotations

from tools.executor import execute_code
from tools.file_reader import read_file
from tools.searcher import search_text

# ---------------------------------------------------------------------------
# Anthropic tool schemas
# ---------------------------------------------------------------------------

REVIEWER_TOOLS = [
    {
        "name": "read_file",
        "description": (
            "Read a file from the project filesystem. Use this to inspect "
            "source files mentioned in what you are reviewing."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative or absolute path to the file."
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "execute_code",
        "description": (
            "Execute code and return the actual output. Use this to test "
            "code you are reviewing — real errors, not inferred ones."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Source code to execute."
                },
                "language": {
                    "type": "string",
                    "enum": ["python", "bash", "javascript"],
                    "description": "Language runtime to use."
                }
            },
            "required": ["code", "language"]
        }
    },
    {
        "name": "search_text",
        "description": (
            "Search for a pattern across files in the project. "
            "Returns matching lines with file paths and line numbers."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Search pattern (grep-compatible)."
                },
                "path": {
                    "type": "string",
                    "description": "Directory or file to search (default: '.').",
                    "default": "."
                }
            },
            "required": ["pattern"]
        }
    }
]


def dispatch_tool(name: str, inputs: dict) -> str:
    """Execute a named tool and return its string result."""
    try:
        if name == "read_file":
            return read_file(inputs["path"])
        if name == "execute_code":
            return execute_code(inputs["code"], inputs.get("language", "python"))
        if name == "search_text":
            return search_text(inputs["pattern"], inputs.get("path", "."))
        return f"Unknown tool: {name}"
    except Exception as exc:
        return f"Tool error ({name}): {exc}"
