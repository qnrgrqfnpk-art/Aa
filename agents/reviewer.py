from __future__ import annotations

import anthropic

from agents.base import (
    DEFAULT_MODEL,
    Persona,
    ReviewResult,
    call_with_retry,
    create_client,
    extract_section,
    extract_text_blocks,
)
from tools import REVIEWER_TOOLS, dispatch_tool

_MAX_TOOL_ROUNDS = 8  # prevent infinite loops


def _make_system_prompt(persona: Persona) -> str:
    return f"""You are {persona.name}.

Your role: {persona.role}

Your success criterion: {persona.success_criterion}

You are reviewing the following INDEPENDENTLY. You have NO knowledge of any \
other reviewer. There is no panel — only you.

You WIN if: {persona.success_criterion}

Your perspective: {persona.perspective}

You are instinctively suspicious of: {persona.adversarial_stance}

INSTRUCTIONS:
- Be specific. Quote exact phrases, cite line numbers, reference file names.
- Be adversarial toward anything that violates your success criterion.
- Do not hedge. If something fails your criterion, say so directly.
- Do not consider other goals or stakeholders — you have one criterion.
- If you have tool access, USE IT. Read the actual files. Run the actual code.
  Report real errors, not inferred ones.

Output format — use these exact section headers:

## Findings
[Your overall assessment]

## Critical Issues
- [Each critical violation of your success criterion]

## Significant Concerns
- [Important but not critical]

## Recommendations
- [Specific, actionable improvements]"""


def review(
    thing: str,
    persona: Persona,
    level: int,
    model: str = DEFAULT_MODEL,
    client: anthropic.Anthropic | None = None,
) -> ReviewResult:
    """
    Run one reviewer agent with an isolated context.
    At level >= 3, the reviewer gets tool access.
    """
    if client is None:
        client = create_client()

    system_prompt = _make_system_prompt(persona)
    tools_used: list[str] = []

    messages: list[dict] = [
        {"role": "user", "content": f"Please review the following:\n\n{thing}"}
    ]

    tool_kwargs: dict = {}
    if level >= 3:
        tool_kwargs["tools"] = REVIEWER_TOOLS

    for _ in range(_MAX_TOOL_ROUNDS):
        _msgs = list(messages)  # snapshot for lambda capture
        response = call_with_retry(
            lambda: client.messages.create(
                model=model,
                max_tokens=4096,
                system=[{
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }],
                messages=_msgs,
                **tool_kwargs,
            ),
            label=f"reviewer {persona.name}",
        )

        if response.stop_reason == "end_turn":
            break

        if response.stop_reason == "tool_use":
            # Add assistant turn to history
            messages.append({"role": "assistant", "content": response.content})

            # Execute each tool call and collect results
            tool_results: list[dict] = []
            for block in response.content:
                if block.type == "tool_use":
                    result_text = dispatch_tool(block.name, block.input)
                    tools_used.append(block.name)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_text,
                    })

            messages.append({"role": "user", "content": tool_results})
        else:
            # Unexpected stop reason — stop looping
            break

    findings = extract_text_blocks(response.content)

    return ReviewResult(
        persona=persona,
        findings=findings,
        critical_issues=extract_section(findings, "Critical Issues"),
        recommendations=extract_section(findings, "Recommendations"),
        level_used=3 if tools_used else 2,
        tools_used=list(dict.fromkeys(tools_used)),  # deduplicated, ordered
    )
