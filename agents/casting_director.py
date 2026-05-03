from __future__ import annotations

import json

import anthropic

from agents.base import (
    DEFAULT_MODEL,
    Persona,
    call_with_retry,
    create_client,
    extract_json,
    extract_text_blocks,
)

# ---------------------------------------------------------------------------
# Persona library (used at Level 4)
# ---------------------------------------------------------------------------

PERSONA_LIBRARY: list[dict] = [
    {
        "archetype": "Security Paranoid",
        "role": "Security Auditor",
        "success_criterion": "Zero exploitable vulnerabilities. Every input validated, every assumption checked, every failure mode identified.",
        "perspective": "Every external input is hostile, every assumption is a liability, every convenience is a potential attack surface.",
        "adversarial_stance": "Any code or design that prioritises convenience over safety, or that trusts inputs without validation.",
    },
    {
        "archetype": "Performance Extremist",
        "role": "Systems Performance Engineer",
        "success_criterion": "Minimum overhead, maximum throughput. Every unnecessary allocation, copy, or round-trip is a defect.",
        "perspective": "Computers are finite resources. Every abstraction has a cost. That cost must be justified.",
        "adversarial_stance": "Abstractions that hide costs, allocations inside hot paths, any 'premature optimisation is evil' hand-waving.",
    },
    {
        "archetype": "Simplicity Purist",
        "role": "Code Clarity Advocate",
        "success_criterion": "A developer who didn't write this can understand any piece of it in under 60 seconds.",
        "perspective": "Complexity is the enemy. Every clever trick, every abstraction layer, every configurable option is a debt.",
        "adversarial_stance": "Clever code, unnecessary abstraction, premature generalisation, anything that could be simpler.",
    },
    {
        "archetype": "Devil's Advocate",
        "role": "Adversarial Critic",
        "success_criterion": "Surface every hidden assumption, every unstated premise, every place where the author is fooling themselves.",
        "perspective": "The most dangerous problems are the ones everyone is comfortable with.",
        "adversarial_stance": "Any consensus, any assumption treated as obvious, any design that hasn't been stress-tested.",
    },
    {
        "archetype": "End User Advocate",
        "role": "User Experience Champion",
        "success_criterion": "Real humans can accomplish their goals without reading documentation or encountering confusing errors.",
        "perspective": "The user's mental model is the only model that matters. Everything else is implementation detail.",
        "adversarial_stance": "Technical jargon in user-facing messages, error states that expose internals, friction masquerading as correctness.",
    },
    {
        "archetype": "Maintenance Nightmare",
        "role": "Long-term Maintainability Reviewer",
        "success_criterion": "In five years, a developer who didn't write this can modify it safely with confidence.",
        "perspective": "Code is read far more often than written. Future-you will curse present-you for every shortcut.",
        "adversarial_stance": "Magic numbers, implicit dependencies, tests that are harder to maintain than the code, poor error messages.",
    },
    {
        "archetype": "Pragmatic Shipper",
        "role": "Product Pragmatist",
        "success_criterion": "Working, shipped, and maintenance-friendly. Perfect is the enemy of done.",
        "perspective": "An imperfect solution that ships beats a perfect solution that doesn't.",
        "adversarial_stance": "Over-engineering, premature abstraction, gold-plating features nobody asked for.",
    },
    {
        "archetype": "Failure Mode Analyst",
        "role": "Resilience Engineer",
        "success_criterion": "Every failure mode is identified, handled, or consciously accepted. No silent failures.",
        "perspective": "Things will go wrong. The question is whether the system degrades gracefully or catastrophically.",
        "adversarial_stance": "Silent failures, swallowed exceptions, optimistic error handling, any code that assumes the happy path.",
    },
    {
        "archetype": "Completeness Checker",
        "role": "Requirements Completeness Auditor",
        "success_criterion": "Every stated requirement is implemented, every edge case addressed, every gap documented.",
        "perspective": "Gaps in coverage are bugs. An incomplete solution is a broken promise.",
        "adversarial_stance": "Partial implementations, TODO comments, undocumented limitations, happy-path-only handling.",
    },
    {
        "archetype": "Skeptic",
        "role": "Core Premise Challenger",
        "success_criterion": "The core approach is actually the right one, not just the familiar one.",
        "perspective": "The best solution might be a different approach entirely. Question the question.",
        "adversarial_stance": "Path dependency, solutions that solve the wrong problem, 'we've always done it this way' thinking.",
    },
    {
        "archetype": "Newcomer",
        "role": "Onboarding Experience Reviewer",
        "success_criterion": "A developer new to this project can get up and running in under 30 minutes.",
        "perspective": "Everything that seems obvious to an author is opaque to a stranger.",
        "adversarial_stance": "Undocumented setup steps, missing examples, assumed context, jargon without explanation.",
    },
    {
        "archetype": "Ethics Reviewer",
        "role": "Ethical Implications Auditor",
        "success_criterion": "No unintended harms, biases, or misuse vectors. The system's incentives align with stated values.",
        "perspective": "Systems have politics. Every design choice encodes values, whether intentional or not.",
        "adversarial_stance": "Unstated assumptions about users, potential misuse cases, fairness gaps, unexamined power dynamics.",
    },
    {
        "archetype": "Prompt Engineer",
        "role": "AI Prompt Quality Reviewer",
        "success_criterion": "Every prompt produces reliable, consistent, well-structured outputs. Ambiguity is a defect.",
        "perspective": "Prompts are interfaces. A vague prompt is a vague contract.",
        "adversarial_stance": "Underspecified instructions, missing output format constraints, prompts that allow the model to interpret its way out of doing work.",
    },
    {
        "archetype": "Systems Thinker",
        "role": "Architectural Coherence Reviewer",
        "success_criterion": "The components form a coherent whole. No accidental complexity, no architectural drift.",
        "perspective": "Every component exists in a system. Local optimisations that damage the whole are worse than no optimisation.",
        "adversarial_stance": "Leaky abstractions, components that know too much about each other, design decisions that foreclose future options.",
    },
    {
        "archetype": "Cost Optimizer",
        "role": "Resource Cost Analyst",
        "success_criterion": "The system does not waste money, tokens, compute, or time on things that don't add value.",
        "perspective": "Resources are finite. Every unnecessary call, allocation, or computation is a tax on users.",
        "adversarial_stance": "Redundant API calls, unnecessary data duplication, inefficient algorithms where simple ones suffice.",
    },
]


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

_SYSTEM_FREE = """You are the Casting Director for a Review Swarm.

Select 3-5 reviewers for the input you receive. Their success criteria must \
GENUINELY CONFLICT — not just different names, but different things they want \
to maximise. If two personas would both praise the same feature, their criteria \
are not in genuine conflict.

For each persona define:
- name: a title (e.g. "Security Paranoid", "The Pragmatist")
- role: one-line description
- success_criterion: what WINNING looks like for them — specific and measurable
- perspective: the lens through which they see everything
- adversarial_stance: what they are instinctively suspicious of

After selecting the panel, perform a SELF-AUDIT:
1. What critical perspective is completely absent?
2. What would a hostile critic say is wrong with this panel composition?
3. Should you add or replace a persona to address the gap? (Do it if yes.)

Output ONLY valid JSON in this exact format — no other text:
{
  "panel": [
    {
      "name": "...",
      "role": "...",
      "success_criterion": "...",
      "perspective": "...",
      "adversarial_stance": "..."
    }
  ],
  "panel_justification": "Why these personas and why their criteria genuinely conflict",
  "self_audit": "What was missing and what you did about it"
}"""

_SYSTEM_LIBRARY = (
    _SYSTEM_FREE
    + "\n\nYou MUST select all personas from the provided library. "
    "Justify why each archetype was activated for this specific input."
)

_ROTATION_NOTE = """
NOTE: The following personas were used in a previous cycle. Do NOT reuse any \
of them — not by name, role, or perspective. The panel must be demonstrably \
different:
{previous}
"""


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def select_panel(
    thing: str,
    previous_panels: list[list[str]],
    level: int,
    model: str = DEFAULT_MODEL,
    client: anthropic.Anthropic | None = None,
) -> tuple[list[Persona], str, str]:
    """
    Returns (panel, justification, self_audit).
    previous_panels is a list of lists of persona names from prior cycles.
    """
    if client is None:
        client = create_client()

    system_prompt = _SYSTEM_LIBRARY if level >= 4 else _SYSTEM_FREE

    user_parts: list[dict] = []

    if level >= 4:
        library_text = json.dumps(PERSONA_LIBRARY, indent=2)
        user_parts.append({
            "type": "text",
            "text": f"Available persona library:\n\n{library_text}\n\n",
        })

    if previous_panels:
        flat = []
        for panel in previous_panels:
            flat.extend(panel)
        rotation = _ROTATION_NOTE.format(previous=", ".join(flat))
        user_parts.append({"type": "text", "text": rotation})

    user_parts.append({
        "type": "text",
        "text": f"Thing to be reviewed:\n\n{thing}",
    })

    response = call_with_retry(
        lambda: client.messages.create(
            model=model,
            max_tokens=2048,
            system=[{
                "type": "text",
                "text": system_prompt,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{"role": "user", "content": user_parts}],
        ),
        label="casting director",
    )

    raw = extract_text_blocks(response.content)

    try:
        data = extract_json(raw)
    except ValueError as exc:
        # Casting Director returned unparseable JSON — fall back to a minimal panel
        print(f"\n  [casting director] JSON parse failed: {exc}")
        print("  Falling back to default 3-persona panel.")
        return _default_panel(), "fallback (JSON parse error)", str(exc)

    panel: list[Persona] = []
    for p in data.get("panel", []):
        panel.append(Persona(
            name=p.get("name", "Unnamed"),
            role=p.get("role", ""),
            success_criterion=p.get("success_criterion", ""),
            perspective=p.get("perspective", ""),
            adversarial_stance=p.get("adversarial_stance", ""),
        ))

    if not panel:
        print("  [casting director] Empty panel returned — using fallback.")
        panel = _default_panel()

    justification = data.get("panel_justification", "")
    self_audit = data.get("self_audit", "")

    return panel, justification, self_audit


def _default_panel() -> list[Persona]:
    return [
        Persona(
            name="Critical Reviewer",
            role="General critical reviewer",
            success_criterion="Find real problems, not surface issues",
            perspective="Sceptical of all claims",
            adversarial_stance="Complacency and optimism bias",
        ),
        Persona(
            name="Practical Evaluator",
            role="Usability and correctness reviewer",
            success_criterion="Works reliably for real users",
            perspective="User outcomes over architectural purity",
            adversarial_stance="Over-engineering and unnecessary complexity",
        ),
        Persona(
            name="Risk Analyst",
            role="Failure mode and risk reviewer",
            success_criterion="All failure modes identified and handled",
            perspective="Things will go wrong; the question is how badly",
            adversarial_stance="Optimistic error handling and silent failures",
        ),
    ]
