#!/usr/bin/env python3
"""
Review Swarm — multi-cycle adversarial AI review for any input.

Usage:
  python swarm.py <input>          # file path, directory, or '-' for stdin
  python swarm.py . --cycles 3 --output report.md --level 3
"""
from __future__ import annotations

import argparse
import os
import sys
import textwrap
import time
from datetime import datetime
from pathlib import Path

import anthropic

from agents.base import (
    DEFAULT_MODEL,
    CycleResult,
    Persona,
    ReviewResult,
    SwarmAudit,
    SynthesisOutput,
    TokenUsage,
    create_client,
    print_agent_header,
    print_banner,
    print_cycle_header,
    print_wrapped,
    print_summary_line,
    _rule,
)
import agents.casting_director as casting_director
import agents.reviewer as reviewer_agent
import agents.meta_critic as meta_critic_agent
import agents.synthesis as synthesis_agent

# Max size for directory input (bytes)
_DIR_MAX_BYTES = 120_000
# File extensions considered when reading a directory
_CODE_EXTS = {".py", ".js", ".ts", ".md", ".txt", ".json", ".yaml", ".yml",
              ".sh", ".toml", ".cfg", ".ini"}
# Files to skip when reading a directory
_SKIP_NAMES = {"__pycache__", ".git", ".venv", "node_modules", ".env"}


# ---------------------------------------------------------------------------
# Input handling
# ---------------------------------------------------------------------------

def _should_include(path: Path) -> bool:
    for part in path.parts:
        if part in _SKIP_NAMES or part.startswith("."):
            return False
    # Skip swarm's own review output files — they balloon context across cycles
    if path.name.startswith("swarm_self_review_") and path.suffix == ".md":
        return False
    return path.suffix in _CODE_EXTS


def load_input(source: str) -> tuple[str, str]:
    """
    Returns (text, description).
    source: file path, directory path, or '-' for stdin.
    """
    if source == "-":
        text = sys.stdin.read()
        return text, "stdin"

    path = Path(source).resolve()

    if not path.exists():
        sys.exit(f"Input not found: {source}")

    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="replace")
        return text, str(path)

    if path.is_dir():
        parts: list[str] = []
        total = 0
        files_included: list[str] = []

        for fpath in sorted(path.rglob("*")):
            if not fpath.is_file():
                continue
            if not _should_include(fpath.relative_to(path)):
                continue
            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = str(fpath.relative_to(path))
            header = f"\n{'='*60}\nFILE: {rel}\n{'='*60}\n"
            chunk = header + content
            if total + len(chunk) > _DIR_MAX_BYTES:
                parts.append(f"\n[... directory scan truncated at {_DIR_MAX_BYTES} bytes ...]")
                break
            parts.append(chunk)
            total += len(chunk)
            files_included.append(rel)

        if not parts:
            sys.exit(f"No readable files found in directory: {source}")

        summary = (
            f"Directory: {path}\n"
            f"Files included ({len(files_included)}): "
            + ", ".join(files_included[:10])
            + ("..." if len(files_included) > 10 else "")
        )
        return "\n".join(parts), summary

    sys.exit(f"Source is neither a file nor directory: {source}")


# ---------------------------------------------------------------------------
# Core swarm run
# ---------------------------------------------------------------------------

def run_swarm(
    thing: str,
    cycles: int,
    level: int,
    model: str,
    verbose: bool,
    client: anthropic.Anthropic,
) -> list[CycleResult]:
    all_results: list[CycleResult] = []
    previous_panels: list[list[str]] = []
    current_thing = thing

    for cycle_num in range(1, cycles + 1):
        print_cycle_header(cycle_num, cycles)

        # --- Casting Director ---
        print_agent_header("CASTING DIRECTOR", level=4 if level >= 4 else 2)
        print("  Selecting panel...")
        panel, justification, self_audit = casting_director.select_panel(
            thing=current_thing,
            previous_panels=previous_panels,
            level=level,
            model=model,
            client=client,
        )
        previous_panels.append([p.name for p in panel])

        print(f"\n  Panel ({len(panel)} reviewers):")
        for p in panel:
            print(f"    - {p.name}: {p.success_criterion[:70]}")
        if justification:
            print(f"\n  Justification: {justification[:200]}")
        if self_audit:
            print(f"\n  Self-audit: {self_audit[:200]}")

        # --- Reviewers ---
        reviews: list[ReviewResult] = []
        cycle_usage = TokenUsage()
        for i, persona in enumerate(panel):
            if i > 0:
                time.sleep(3)  # brief pause between reviewers to avoid rate limits
            tools_hint = " (with tools)" if level >= 3 else ""
            print(f"\n  Running reviewer: {persona.name}{tools_hint}...")
            result, usage = reviewer_agent.review(
                thing=current_thing,
                persona=persona,
                level=level,
                model=model,
                client=client,
            )
            cycle_usage = cycle_usage + usage
            reviews.append(result)

            print_agent_header(
                f"REVIEWER: {persona.name}",
                level=result.level_used,
                tools=result.tools_used if result.tools_used else None,
            )
            if result.findings.strip():
                print_wrapped(result.findings)
            else:
                print("  [no findings produced]")

        # Warn if majority of reviewers produced no output (correlated failure)
        empty_count = sum(1 for r in reviews if not r.findings.strip())
        if empty_count > len(reviews) / 2:
            print(
                f"\n  WARNING: {empty_count}/{len(reviews)} reviewers produced "
                "no output — correlated failure detected. The swarm is functioning "
                "as a single-reviewer system. Consider: re-running with --level 2 "
                "(no tools, avoids tool-loop stalls) or reducing input size."
            )

        # --- Meta-Critic ---
        print("\n  Running meta-critic...")
        print_agent_header("META-CRITIC", level=2)
        audit, mc_usage = meta_critic_agent.audit(
            reviews=reviews,
            panel=panel,
            model=model,
            client=client,
        )
        cycle_usage = cycle_usage + mc_usage

        if audit.groupthink_findings:
            print("  Groupthink detected:")
            for item in audit.groupthink_findings:
                print(f"    - {item}")
        if audit.missing_perspectives:
            print("  Missing perspectives:")
            for item in audit.missing_perspectives:
                print(f"    - {item}")
        if audit.blind_spots:
            print("  Blind spots:")
            for item in audit.blind_spots:
                print(f"    - {item}")
        if audit.swarm_failure_modes:
            print("  Swarm failure modes:")
            for item in audit.swarm_failure_modes:
                print(f"    - {item}")
        if audit.execution_quality:
            print("  Execution quality:")
            for item in audit.execution_quality:
                print(f"    - {item}")

        # --- Synthesis ---
        print("\n  Running synthesis...")
        print_agent_header("SYNTHESIS", level=2)
        synthesis, syn_usage = synthesis_agent.synthesize(
            thing=current_thing,
            reviews=reviews,
            audit=audit,
            model=model,
            client=client,
        )
        cycle_usage = cycle_usage + syn_usage

        print("\n  Improved version:")
        print_wrapped(synthesis.improved_thing[:2000] + (
            "\n  [... truncated for display, see --output for full version ...]"
            if len(synthesis.improved_thing) > 2000 else ""
        ))

        if synthesis.changes_made:
            print("  Changes made:")
            for c in synthesis.changes_made[:10]:
                print(f"    - {c}")

        if synthesis.owner_decisions:
            print(f"\n  Owner decisions ({len(synthesis.owner_decisions)}):")
            for od in synthesis.owner_decisions:
                print(f"    - {od}")

        print(f"\n  Cycle tokens: {cycle_usage}")

        cycle_result = CycleResult(
            cycle_number=cycle_num,
            panel=panel,
            reviews=reviews,
            audit=audit,
            synthesis=synthesis,
            token_usage=cycle_usage,
        )
        all_results.append(cycle_result)

        # Feed improved version to next cycle, with size-growth check
        if synthesis.improved_thing.strip():
            original_len = len(thing)
            new_len = len(synthesis.improved_thing)
            if original_len > 0 and new_len > original_len * 3:
                print(
                    f"\n  WARNING: synthesis output ({new_len:,} chars) is "
                    f"{new_len/original_len:.1f}× the original input size "
                    f"({original_len:,} chars). Context may grow unwieldy in "
                    "subsequent cycles."
                )
            current_thing = synthesis.improved_thing
        else:
            print("  [synthesis produced empty improved version — reusing previous input]")

    return all_results


# ---------------------------------------------------------------------------
# Final summary
# ---------------------------------------------------------------------------

def print_final_summary(results: list[CycleResult]) -> None:
    print()
    print(_rule("="))
    print("  FINAL SUMMARY")
    print(_rule("="))

    all_levels: list[int] = []
    level3_components: list[str] = []
    level2_components: list[str] = []
    all_owner_decisions: list[str] = []

    for cr in results:
        for r in cr.reviews:
            all_levels.append(r.level_used)
            label = f"Reviewer '{r.persona.name}' cycle {cr.cycle_number}"
            if r.level_used >= 3:
                tools_str = ", ".join(r.tools_used)
                level3_components.append(f"{label} (tools: {tools_str})")
            else:
                level2_components.append(label)
        all_levels.append(cr.audit.level_used)
        all_levels.append(cr.synthesis.level_used)
        level2_components.append(f"Meta-Critic cycle {cr.cycle_number}")
        level2_components.append(f"Synthesis cycle {cr.cycle_number}")
        all_owner_decisions.extend(cr.synthesis.owner_decisions)

    total_usage = TokenUsage()
    for cr in results:
        total_usage = total_usage + cr.token_usage

    max_level = max(all_levels) if all_levels else 2
    print()
    print_summary_line("Highest level achieved:", f"Level {max_level}")
    print_summary_line("Cycles completed:", str(len(results)))
    print_summary_line("Total owner decisions:", str(len(all_owner_decisions)))
    print_summary_line("Total tokens used:", str(total_usage))

    if level3_components:
        print()
        print("  Level 3 components (used tools):")
        for c in level3_components:
            print(f"    - {c}")

    if level2_components:
        print()
        print("  Level 2 components (isolated API calls):")
        for c in level2_components[:8]:
            print(f"    - {c}")
        if len(level2_components) > 8:
            print(f"    ... and {len(level2_components)-8} more")

    if all_owner_decisions:
        print()
        print("  Owner decisions requiring human input:")
        for od in all_owner_decisions:
            wrapped = textwrap.fill(
                od, width=66, initial_indent="    - ", subsequent_indent="      "
            )
            print(wrapped)

    print()
    print("  Honest assessment:")
    if max_level >= 3:
        print("    Level 3: Tool access was available and used. This is")
        print("    sophisticated prompt chaining with real tool execution.")
        print("    Agents ran code and read files, not just inferred.")
    else:
        print("    Level 2: Isolated API calls with no shared state.")
        print("    Genuine context isolation, but no tool access.")
        print("    Sophisticated prompt chaining, not autonomous agency.")
    print()


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------

def write_markdown_report(
    results: list[CycleResult],
    description: str,
    level: int,
    model: str,
    output_path: str,
) -> None:
    lines: list[str] = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    lines += [
        "# Review Swarm Report",
        "",
        f"**Input:** {description}  ",
        f"**Date:** {now}  ",
        f"**Model:** {model}  ",
        f"**Level:** {level}  ",
        f"**Cycles:** {len(results)}  ",
        "",
        "---",
        "",
    ]

    for cr in results:
        lines += [
            f"## Cycle {cr.cycle_number}",
            "",
            "### Panel",
            "",
        ]
        for p in cr.panel:
            lines += [
                f"**{p.name}** — {p.role}  ",
                f"- Success criterion: {p.success_criterion}  ",
                f"- Perspective: {p.perspective}  ",
                f"- Adversarial stance: {p.adversarial_stance}  ",
                "",
            ]

        lines += ["### Reviews", ""]
        for r in cr.reviews:
            level_note = (
                f"Level {r.level_used}"
                + (f" (tools: {', '.join(r.tools_used)})" if r.tools_used else "")
            )
            lines += [
                f"#### {r.persona.name} — {level_note}",
                "",
                r.findings,
                "",
            ]

        lines += ["### Meta-Critic Swarm Audit", ""]

        def section(title: str, items: list[str]) -> list[str]:
            if not items:
                return []
            result = [f"**{title}**", ""]
            for item in items:
                result.append(f"- {item}")
            result.append("")
            return result

        lines += section("Groupthink Detected", cr.audit.groupthink_findings)
        lines += section("False Consensus", cr.audit.false_consensus)
        lines += section("Missing Perspectives", cr.audit.missing_perspectives)
        lines += section("Swarm Failure Modes", cr.audit.swarm_failure_modes)
        lines += section("Blind Spots", cr.audit.blind_spots)

        lines += [
            "### Synthesis",
            "",
            "#### Improved Version",
            "",
            cr.synthesis.improved_thing,
            "",
        ]
        lines += section("Changes Made", cr.synthesis.changes_made)
        lines += section("Owner Decisions", cr.synthesis.owner_decisions)
        lines += section("Unresolved Tensions", cr.synthesis.unresolved_tensions)
        lines += ["---", ""]

    # Aggregate owner decisions
    all_od = []
    for cr in results:
        all_od.extend(cr.synthesis.owner_decisions)
    if all_od:
        lines += ["## All Owner Decisions", ""]
        for od in all_od:
            lines.append(f"- {od}")
        lines += ["", "---", ""]

    lines += [
        "## Agency Level Log",
        "",
        "| Component | Cycle | Level | Notes |",
        "|-----------|-------|-------|-------|",
    ]
    for cr in results:
        for r in cr.reviews:
            note = ", ".join(r.tools_used) if r.tools_used else "isolated context"
            lines.append(
                f"| Reviewer: {r.persona.name} | {cr.cycle_number} "
                f"| {r.level_used} | {note} |"
            )
        lines.append(
            f"| Meta-Critic | {cr.cycle_number} | 2 | no tools, swarm-only input |"
        )
        lines.append(
            f"| Synthesis | {cr.cycle_number} | 2 | no tools |"
        )
    lines += [
        "",
        "_Level 2 = isolated API call. Level 3 = tool access used._",
        "_Honest label: sophisticated prompt chaining with optional tool execution._",
    ]

    Path(output_path).write_text("\n".join(lines), encoding="utf-8")
    print(f"\n  Report saved to: {output_path}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Review Swarm — adversarial multi-agent review",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              python swarm.py README.md --cycles 2
              python swarm.py . --cycles 3 --output report.md --level 3
              echo "Should we rewrite in Rust?" | python swarm.py -
        """),
    )
    parser.add_argument(
        "input",
        metavar="INPUT",
        help="File path, directory path, or '-' for stdin",
    )
    parser.add_argument(
        "--cycles", "-c",
        type=int,
        default=2,
        choices=[1, 2, 3],
        metavar="{1,2,3}",
        help="Number of review cycles (default: 2)",
    )
    parser.add_argument(
        "--output", "-o",
        metavar="FILE",
        help="Save full report to markdown file",
    )
    parser.add_argument(
        "--level", "-l",
        type=int,
        default=3,
        choices=[2, 3, 4],
        metavar="{2,3,4}",
        help="Agency level: 2=isolated, 3=tools, 4=dynamic (default: 3)",
    )
    parser.add_argument(
        "--model", "-m",
        default=DEFAULT_MODEL,
        help=f"Anthropic model (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show verbose output",
    )
    args = parser.parse_args()

    thing, description = load_input(args.input)

    client = create_client()

    print_banner(
        "REVIEW SWARM",
        subtitle=(
            f"Input: {description[:60]}  |  "
            f"Cycles: {args.cycles}  |  "
            f"Level: {args.level}  |  "
            f"Model: {args.model}"
        ),
    )

    print(
        "\n  Honest label: This system runs separate API calls per agent "
        "with isolated contexts.\n"
        "  Level 3 adds real tool execution. This is sophisticated prompt "
        "chaining, not\n  autonomous agency — and it knows that."
    )

    results = run_swarm(
        thing=thing,
        cycles=args.cycles,
        level=args.level,
        model=args.model,
        verbose=args.verbose,
        client=client,
    )

    print_final_summary(results)

    if args.output:
        write_markdown_report(
            results=results,
            description=description,
            level=args.level,
            model=args.model,
            output_path=args.output,
        )


if __name__ == "__main__":
    main()
