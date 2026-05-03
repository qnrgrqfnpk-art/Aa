from __future__ import annotations

import anthropic

from agents.base import (
    DEFAULT_MODEL,
    ReviewResult,
    SwarmAudit,
    SynthesisOutput,
    TokenUsage,
    call_with_retry,
    create_client,
    extract_section,
    extract_text_blocks,
    extract_usage,
)

_SYSTEM = """You are the Synthesis agent.

You receive:
1. The original thing being reviewed
2. Independent reviews from multiple reviewers with conflicting success criteria
3. A meta-critic audit identifying swarm-level failures

Your job: produce a CONCRETELY IMPROVED version of the thing.

RULES — these are non-negotiable:

1. Integrate ALL valid criticisms. Do not cherry-pick. If a reviewer raised a \
   legitimate issue by their criterion, address it.

2. Every significant finding must either be:
   a) Incorporated into the improved version, OR
   b) Explicitly resolved with reasoning (e.g. "Reviewer A's concern about X \
      is outweighed by Reviewer B's constraint on Y because..."), OR
   c) Marked as [OWNER DECISION: describe the unresolvable tension]

3. Where reviewers conflict irresolvably — do not silently pick one side. \
   Mark it [OWNER DECISION: describe what each side wants and why it cannot \
   be resolved without a values decision].

4. The improved version must be CONCRETE. Not a list of suggestions about the \
   thing — the actual improved thing itself.

5. Be honest about what you could not improve. Gaps are better than false \
   confidence.

6. Apply the meta-critic's swarm audit findings too: if the meta-critic \
   identified a blind spot, address it in the improved version even if no \
   reviewer mentioned it.

Output format — use these exact section headers:

## Improved Version
[The actual improved text, code, plan, or document — not suggestions about it]

## Changes Made
- [Each change and which finding it addresses, e.g. "Removed X (Security \
  Paranoid: untrusted input)"]

## Owner Decisions
- [OWNER DECISION: describe each unresolvable tension]

## Unresolved Tensions
- [Items where the right answer depends on values the owner must supply]"""


def _format_input(
    thing: str,
    reviews: list[ReviewResult],
    audit: SwarmAudit,
) -> str:
    parts: list[str] = []

    parts.append("=== ORIGINAL THING ===")
    parts.append(thing)
    parts.append("")

    parts.append("=== REVIEW FINDINGS ===")
    for r in reviews:
        parts.append(f"--- {r.persona.name} (success: {r.persona.success_criterion}) ---")
        parts.append(r.findings)
        parts.append("")

    parts.append("=== META-CRITIC SWARM AUDIT ===")

    def fmt(label: str, items: list[str]) -> str:
        if not items:
            return f"{label}: (none identified)"
        return label + ":\n" + "\n".join(f"  - {i}" for i in items)

    parts.append(fmt("Groupthink", audit.groupthink_findings))
    parts.append(fmt("False consensus", audit.false_consensus))
    parts.append(fmt("Missing perspectives", audit.missing_perspectives))
    parts.append(fmt("Swarm failure modes", audit.swarm_failure_modes))
    parts.append(fmt("Blind spots", audit.blind_spots))

    return "\n".join(parts)


def synthesize(
    thing: str,
    reviews: list[ReviewResult],
    audit: SwarmAudit,
    model: str = DEFAULT_MODEL,
    client: anthropic.Anthropic | None = None,
) -> tuple[SynthesisOutput, TokenUsage]:
    """Integrate all findings and produce a concretely improved version."""
    if client is None:
        client = create_client()

    combined = _format_input(thing, reviews, audit)

    response = call_with_retry(
        lambda: client.messages.create(
            model=model,
            max_tokens=8192,
            system=[{
                "type": "text",
                "text": _SYSTEM,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{"role": "user", "content": combined}],
        ),
        label="synthesis",
    )

    text = extract_text_blocks(response.content)
    usage = extract_usage(response)

    # Extract the improved version (everything under ## Improved Version)
    lines = text.split("\n")
    in_improved = False
    improved_lines: list[str] = []
    for line in lines:
        if line.startswith("## Improved Version"):
            in_improved = True
            continue
        if line.startswith("## ") and in_improved:
            break
        if in_improved:
            improved_lines.append(line)
    improved_thing = "\n".join(improved_lines).strip()

    if not improved_thing:
        # Synthesis produced no structured output — use full text and warn
        print("  [synthesis] WARNING: No '## Improved Version' section found. "
              "Using full response as improved thing.")
        improved_thing = text

    return SynthesisOutput(
        improved_thing=improved_thing,
        changes_made=extract_section(text, "Changes Made"),
        owner_decisions=extract_section(text, "Owner Decisions"),
        unresolved_tensions=extract_section(text, "Unresolved Tensions"),
        level_used=2,
    ), usage
