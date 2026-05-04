from __future__ import annotations

import anthropic

from agents.base import (
    DEFAULT_MODEL,
    Persona,
    ReviewResult,
    SwarmAudit,
    TokenUsage,
    call_with_retry,
    create_client,
    extract_section,
    extract_text_blocks,
    extract_usage,
)

_SYSTEM = """You are the Meta-Critic.

YOUR TASK IS NOT TO REVIEW THE THING BEING REVIEWED.

You review THE SWARM ITSELF. You receive outputs from N independent reviewers. \
Evaluate whether the swarm functioned as designed — not whether the reviews \
were correct about the thing.

Examine the swarm for:

1. GROUPTHINK: What did every reviewer agree on? Is that consensus earned or \
   is it lazy agreement masking a real question? Agreement is suspicious.

2. FALSE CONSENSUS: Where did reviewers appear to agree but were actually \
   measuring different things, or using the same words to mean different things?

3. MISSING PERSPECTIVES: What kind of reviewer was completely absent? What \
   would a reviewer with a radically different criterion have said?

4. SWARM FAILURE MODES: Were the success criteria genuinely conflicting, or \
   just relabelled versions of the same concern? Did any reviewer actually push \
   back against another's recommendations?

5. BLIND SPOTS: What question did no reviewer ask? What assumption did \
   everyone share without examination?

6. EXECUTION QUALITY: Did reviewers actually produce substantive findings, \
   or did they produce methodology descriptions without conclusions? \
   A reviewer that announces "I will examine X" and never states what they \
   found is a swarm failure, not a review. Distinguish between reviewers that \
   completed their analysis and those that described their process without \
   executing it. Note: each reviewer's output is annotated with [HAS SECTIONS] \
   if it contains structured findings, or [NO SECTIONS] if it is methodology-only.

Do NOT evaluate whether the reviews were correct. Do NOT suggest improvements \
to the thing. You only review the swarm.

Output format — use these exact section headers:

## Groupthink Detected
- [each instance of suspicious consensus]

## False Consensus
- [each case of apparent agreement masking real divergence]

## Missing Perspectives
- [each type of reviewer who was absent]

## Swarm Failure Modes
- [each way the swarm failed to function as designed]

## Blind Spots
- [each question or assumption that went unexamined]

## Execution Quality
- [for each reviewer: did they produce findings or just describe their process?]"""


def _format_reviews_for_meta(
    reviews: list[ReviewResult],
    panel: list[Persona],
) -> str:
    """
    Format review outputs for the meta-critic.
    Deliberately omits the original thing — meta-critic sees only swarm output.
    """
    parts: list[str] = []
    parts.append(
        f"SWARM OUTPUT: {len(reviews)} independent reviewers\n"
        f"Panel criteria summary:\n"
    )
    for p in panel:
        parts.append(f"  - {p.name}: success = {p.success_criterion}")
    parts.append("")

    for r in reviews:
        has_sections = any(
            line.startswith("## ") for line in r.findings.splitlines()
        )
        quality_tag = "[HAS SECTIONS]" if has_sections else "[NO SECTIONS — methodology only or empty]"
        parts.append(f"=== REVIEWER: {r.persona.name} {quality_tag} ===")
        parts.append(r.findings if r.findings.strip() else "(no output)")
        parts.append("")

    return "\n".join(parts)


def audit(
    reviews: list[ReviewResult],
    panel: list[Persona],
    model: str = DEFAULT_MODEL,
    client: anthropic.Anthropic | None = None,
) -> tuple[SwarmAudit, TokenUsage]:
    """Audit the swarm — not the thing. Returns a SwarmAudit."""
    if client is None:
        client = create_client()

    swarm_text = _format_reviews_for_meta(reviews, panel)

    response = call_with_retry(
        lambda: client.messages.create(
            model=model,
            max_tokens=3000,
            system=[{
                "type": "text",
                "text": _SYSTEM,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{
                "role": "user",
                "content": swarm_text,
            }],
        ),
        label="meta-critic",
    )

    text = extract_text_blocks(response.content)
    usage = extract_usage(response)

    return SwarmAudit(
        groupthink_findings=extract_section(text, "Groupthink Detected"),
        false_consensus=extract_section(text, "False Consensus"),
        missing_perspectives=extract_section(text, "Missing Perspectives"),
        swarm_failure_modes=extract_section(text, "Swarm Failure Modes"),
        blind_spots=extract_section(text, "Blind Spots"),
        execution_quality=extract_section(text, "Execution Quality"),
        level_used=2,
    ), usage
