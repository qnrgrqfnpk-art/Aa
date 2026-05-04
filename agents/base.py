from __future__ import annotations

import json
import os
import re
import textwrap
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, TypeVar

import anthropic

T = TypeVar("T")

DEFAULT_MODEL = "claude-sonnet-4-6"
TERMINAL_WIDTH = 72


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class Persona:
    name: str
    role: str
    success_criterion: str
    perspective: str
    adversarial_stance: str


@dataclass
class ReviewResult:
    persona: Persona
    findings: str
    critical_issues: list[str]
    recommendations: list[str]
    level_used: int
    tools_used: list[str] = field(default_factory=list)


@dataclass
class SwarmAudit:
    groupthink_findings: list[str]
    false_consensus: list[str]
    missing_perspectives: list[str]
    swarm_failure_modes: list[str]
    blind_spots: list[str]
    execution_quality: list[str] = field(default_factory=list)
    level_used: int = 2


@dataclass
class SynthesisOutput:
    improved_thing: str
    changes_made: list[str]
    owner_decisions: list[str]
    unresolved_tensions: list[str]
    level_used: int = 2


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_creation_tokens=self.cache_creation_tokens + other.cache_creation_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
        )

    def __str__(self) -> str:
        parts = [f"in={self.input_tokens}", f"out={self.output_tokens}"]
        if self.cache_read_tokens:
            parts.append(f"cache_hit={self.cache_read_tokens}")
        return "  ".join(parts)


def extract_usage(response) -> TokenUsage:
    u = getattr(response, "usage", None)
    if u is None:
        return TokenUsage()
    return TokenUsage(
        input_tokens=getattr(u, "input_tokens", 0),
        output_tokens=getattr(u, "output_tokens", 0),
        cache_creation_tokens=getattr(u, "cache_creation_input_tokens", 0),
        cache_read_tokens=getattr(u, "cache_read_input_tokens", 0),
    )


@dataclass
class CycleResult:
    cycle_number: int
    panel: list[Persona]
    reviews: list[ReviewResult]
    audit: SwarmAudit
    synthesis: SynthesisOutput
    token_usage: TokenUsage = field(default_factory=TokenUsage)


# ---------------------------------------------------------------------------
# API client
# ---------------------------------------------------------------------------

def create_client() -> anthropic.Anthropic:
    """
    Build an Anthropic client. Tries auth sources in order:
    1. ANTHROPIC_API_KEY env var (standard key)
    2. ANTHROPIC_AUTH_TOKEN env var (OAuth Bearer token)
    3. CLAUDE_SESSION_INGRESS_TOKEN_FILE (Claude Code web session token)
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if api_key:
        return anthropic.Anthropic(api_key=api_key)

    auth_token = os.environ.get("ANTHROPIC_AUTH_TOKEN")
    if auth_token:
        return anthropic.Anthropic(auth_token=auth_token)

    # Claude Code web/mobile environment: read session Bearer token
    token_file = os.environ.get("CLAUDE_SESSION_INGRESS_TOKEN_FILE")
    if token_file and os.path.exists(token_file):
        token = Path(token_file).read_text().strip()
        if token:
            return anthropic.Anthropic(auth_token=token)

    raise SystemExit(
        "No Anthropic credentials found.\n"
        "Set ANTHROPIC_API_KEY=sk-ant-... and retry."
    )


def call_with_retry(fn: Callable[[], T], label: str = "") -> T:
    """
    Call fn(), retrying on rate limit errors with exponential backoff.
    Delays: 10s, 30s, 60s, 120s before giving up.
    """
    delays = [10, 30, 60, 120]
    for attempt, delay in enumerate(delays):
        try:
            return fn()
        except anthropic.RateLimitError as exc:
            if attempt == len(delays) - 1:
                raise
            hint = f" [{label}]" if label else ""
            print(f"\n  [rate limit{hint}] waiting {delay}s before retry "
                  f"({attempt+1}/{len(delays)})...")
            time.sleep(delay)
    # unreachable, but satisfies type checker
    return fn()


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def extract_json(text: str) -> dict:
    """Extract JSON from model output, handling markdown code fences."""
    stripped = text.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", stripped)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass
    # Last resort: find first { ... } block
    match = re.search(r"(\{[\s\S]*\})", stripped)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    raise ValueError(f"Could not parse JSON from model output:\n{text[:400]}")


def extract_section(text: str, section_name: str) -> list[str]:
    """Extract bullet-point items from a named markdown section."""
    lines = text.split("\n")
    in_section = False
    items: list[str] = []
    for line in lines:
        if line.startswith("#") and section_name.lower() in line.lower():
            in_section = True
            continue
        if line.startswith("#") and in_section:
            break
        if in_section and line.strip().startswith("-"):
            item = line.strip().lstrip("-").strip()
            if item:
                items.append(item)
    return items


def extract_text_blocks(content: list) -> str:
    """Pull plain text from an Anthropic response content list."""
    parts = []
    for block in content:
        if hasattr(block, "text"):
            parts.append(block.text)
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Terminal output helpers
# ---------------------------------------------------------------------------

def _rule(char: str = "=") -> str:
    return char * TERMINAL_WIDTH


def print_banner(title: str, subtitle: str = "") -> None:
    print()
    print(_rule("="))
    print(f"  {title}")
    if subtitle:
        print(f"  {subtitle}")
    print(_rule("="))


def print_cycle_header(cycle: int, total: int) -> None:
    print()
    print(_rule("-"))
    print(f"  CYCLE {cycle}/{total}")
    print(_rule("-"))


def print_agent_header(label: str, level: int, tools: list[str] | None = None) -> None:
    tool_str = f"  (used: {', '.join(tools)})" if tools else ""
    level_str = f"Level {level}"
    print(f"\n[{label}]  {level_str}{tool_str}")
    print(_rule("."))


def print_wrapped(text: str, indent: int = 2) -> None:
    prefix = " " * indent
    for paragraph in text.split("\n\n"):
        lines = paragraph.split("\n")
        for line in lines:
            if line.strip().startswith("-") or line.strip().startswith("#"):
                print(prefix + line.rstrip())
            else:
                wrapped = textwrap.fill(
                    line, width=TERMINAL_WIDTH - indent,
                    initial_indent=prefix, subsequent_indent=prefix
                )
                print(wrapped)
        print()


def print_summary_line(label: str, value: str) -> None:
    print(f"  {label:<22} {value}")
