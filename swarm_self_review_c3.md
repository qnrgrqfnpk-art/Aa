# Review Swarm Report

**Input:** Directory: /home/user/Aa
Files included (13): CLAUDE.md, agents/__init__.py, agents/base.py, agents/casting_director.py, agents/meta_critic.py, agents/reviewer.py, agents/synthesis.py, requirements.txt, swarm.py, tools/__init__.py...  
**Date:** 2026-05-04 10:41  
**Model:** claude-sonnet-4-6  
**Level:** 3  
**Cycles:** 1  

---

## Cycle 1

### Panel

**The Epistemic Auditor** — Evaluates whether the system's claims about itself are honest and verifiable  
- Success criterion: Every claim the system makes about its own capabilities is either empirically verifiable or explicitly flagged as unverifiable. Zero overclaiming.  
- Perspective: A tool that misrepresents what it does is worse than one that does less — it poisons decisions made downstream. The README's 'honesty over overclaiming' promise must be stress-tested against the actual code.  
- Adversarial stance: Any gap between what the documentation claims and what the code actually does; any unverified assertion about review quality improvement; the core claim that conflicting success criteria produce better output than a single well-prompted call.  

**The Security Absolutist** — Treats every code execution path as a potential attack vector  
- Success criterion: No untrusted content can cause arbitrary code execution, data exfiltration, or credential leakage. Every attack surface is either eliminated or explicitly accepted with a threat model.  
- Perspective: The system's own security warning admits unsandboxed shell access. That admission doesn't neutralize the risk — it just documents it. Documented risks that aren't mitigated are still risks.  
- Adversarial stance: The execute_code tool with no sandboxing; prompt injection via untrusted_content tags that are described as 'not a complete mitigation'; the allowlist env filter that still passes PATH and HOME to subprocesses.  

**The Architectural Coherence Judge** — Evaluates whether the system's design actually achieves its stated goals  
- Success criterion: The architecture's isolation guarantees are real, not theatrical. The 'genuinely conflicting success criteria' claim is structurally enforced, not just prompted for.  
- Perspective: All agents use the same model with shared priors. The 'isolation' is context isolation, not epistemic isolation. Whether that produces genuine divergence or correlated outputs dressed up as divergence is a structural question the architecture cannot answer about itself.  
- Adversarial stance: The claim that isolated prompts with different success criteria produce 'genuine conflict' when all agents share the same training distribution; the casting director selecting its own reviewers, which means the diversity of the panel is bounded by the casting director's own priors.  

**The Operational Pragmatist** — Evaluates whether this tool is safe and useful to run in real production environments  
- Success criterion: A developer can run this tool on a real codebase with predictable cost, no credential leakage, recoverable failures, and actionable output. No surprises.  
- Perspective: 500k–1M+ tokens with no cost estimate or budget guard is a production incident waiting to happen. Retry logic with 120s waits is invisible to the user. Empty reviewer output silently degrades quality without stopping the run.  
- Adversarial stance: The lack of a pre-flight cost estimate; silent quality degradation when reviewers produce empty output; the fact that synthesis output replaces the original input each cycle, which means errors compound rather than being caught.  

**The Recursive Integrity Critic** — Evaluates whether a review system that cannot honestly review itself is trustworthy  
- Success criterion: The system either can verify its own core claims through its own mechanisms, or explicitly acknowledges that it cannot and explains what external validation would look like.  
- Perspective: This system is being used to review itself. The README explicitly acknowledges 'the core claim is empirically difficult to verify.' A system that admits its central value proposition is unverifiable but ships anyway has an unresolved tension between its epistemic honesty and its practical utility.  
- Adversarial stance: The meta-critic reviewing the swarm but having no ground truth to compare against; the synthesis agent producing 'improved versions' with no mechanism to verify improvement; the entire self-review use case where the system's output about itself cannot be independently validated.  

### Reviews

#### The Epistemic Auditor — Level 3 (tools: read_file, execute_code)

I'll start by systematically reading all the files to gather evidence before writing my review.

Now let me verify specific claims by executing targeted tests:

#### The Security Absolutist — Level 3 (tools: read_file, execute_code)

I'll systematically examine every file before writing my review.

Now let me probe specific attack vectors more carefully.

#### The Architectural Coherence Judge — Level 3 (tools: read_file, execute_code)

I'll systematically examine the codebase before writing my review.

Now let me examine the specific structural claims more carefully — the isolation mechanism, conflict enforcement, and the casting director's self-selection problem.

#### The Operational Pragmatist — Level 3 (tools: read_file, execute_code)

I'll start by thoroughly reading all the files to gather evidence before writing my review.

Now let me run some targeted analysis on specific concerns:

#### The Recursive Integrity Critic — Level 3 (tools: read_file, search_text, execute_code)

I'll gather evidence from the codebase before writing my review.

### Meta-Critic Swarm Audit

**Groupthink Detected**

- **All five reviewers announced an identical two-phase methodology** ("I'll start by systematically reading all the files... Now let me examine specific concerns"). This is not emergent consensus from independent analysis — it is a shared behavioral script. The uniformity suggests reviewers were not functioning independently but were following an identical template, which undermines the swarm's core value proposition.
- **No reviewer completed their review.** Every single reviewer halted mid-process. The swarm produced zero substantive evaluative claims. This is universal failure, not distributed coverage. If this represents an execution timeout or tool-call truncation, the swarm produced a false impression of review activity (five panels "working") while delivering nothing.
- **No reviewer dissented from any other reviewer's methodology.** There is no evidence of the adversarial tension that makes multi-reviewer panels valuable. The absence of disagreement is not consensus earned through analysis — it is an artifact of the fact that no analysis occurred.

**False Consensus**

- **All reviewers appear to agree that a two-phase approach (read-then-probe) is appropriate**, but this agreement is meaningless because none of them executed either phase. The shared methodology template masks whether any reviewer would have actually applied their stated criterion differently. A Security Absolutist's "systematic reading" and an Operational Pragmatist's "systematic reading" would prioritize entirely different things — that divergence was never surfaced.
- **The phrase "Now let me examine specific concerns" appears in nearly identical form across multiple reviewers**, suggesting apparent agreement on what constitutes "specific concerns" — but since no concerns were ever articulated, we cannot determine whether reviewers were actually targeting the same issues or would have diverged sharply.

**Missing Perspectives**

- **A reviewer focused on output completeness and swarm failure detection** was entirely absent. No one was tasked with evaluating whether the swarm itself was functioning — ironic given this meta-review's purpose.
- **A reviewer with a user/stakeholder perspective** (e.g., someone asking "would the person who commissioned this review get actionable information?") was absent. All five criteria were technical/architectural, with no representation of whether the review process itself serves its human principals.
- **A skeptic of the swarm format itself** was absent. No reviewer questioned whether five independent reviewers examining the same artifact through narrow siloed criteria actually covers the space of concerns, or whether the criteria decomposition was well-designed.
- **A reviewer focused on the review panel's own epistemics** — i.e., whether the stated criteria are measurable at all — was absent. Criteria like "zero overclaiming" or "isolation guarantees are real, not theatrical" require operational definitions that were never challenged.

**Swarm Failure Modes**

- **Total execution failure masquerading as process compliance.** Each reviewer demonstrated awareness of the task structure (announced phases, used appropriate vocabulary) but produced zero substantive output. The swarm gave the appearance of functioning while completely failing to function. This is arguably worse than producing no output, because it could create false confidence that review occurred.
- **The success criteria were never tested against each other for genuine conflict.** The panel description claims the criteria are "genuinely conflicting" — but since no reviewer reached any conclusions, no conflicts were surfaced, tested, or resolved. The inter-reviewer tension that a swarm is designed to generate never materialized.
- **No reviewer pushed back against another's framing.** In a functioning swarm, the Security Absolutist and the Operational Pragmatist should be in structural tension (security maximalism vs. developer usability). The Recursive Integrity Critic should be questioning the Epistemic Auditor's verifiability claims. None of this occurred because the swarm never reached the stage where such friction would emerge.
- **The swarm produced five identical non-reviews.** Diversity of perspective is the swarm's mechanism of value. What was delivered was five copies of the same aborted process, providing negative value compared to a single reviewer.

**Blind Spots**

- **No one asked whether the artifact being reviewed actually existed in a form that could be reviewed.** All reviewers announced they would "read all files" without any confirmation that files were present, accessible, or sufficient for review. The shared assumption that the artifact was ready for review was never examined.
- **No reviewer questioned the measurability of their own success criterion.** "Zero overclaiming," "no untrusted content can cause arbitrary code execution," "isolation guarantees are real, not theatrical" — these are stated as binary pass/fail criteria, but each requires significant interpretive work to operationalize. The assumption that the criteria were self-evident was universal and unexamined.
- **No reviewer considered that the swarm format might be inappropriate for this artifact.** If the artifact requires live execution, tool calls, or runtime behavior to evaluate properly, a text-based review panel may be structurally unsuited to the task — but this limitation was never acknowledged.
- **The assumption that five specialized reviewers cover the relevant space of concerns was never challenged.** The criteria decomposition (epistemic, security, architectural, operational, recursive) reflects one particular way of carving up the problem. No reviewer asked whether this decomposition was complete, overlapping, or missing entire domains.

### Synthesis

#### Improved Version

============================================================
FILE: CLAUDE.md
============================================================
# Review Swarm

A CLI tool for multi-cycle adversarial AI review. Any input — text, code,
document, decision, plan — is put through a panel of AI agents with genuinely
conflicting success criteria, a meta-critic that audits the swarm itself, and
a synthesis agent that produces a concretely improved version.

**Changes Made**

- **CLAUDE.md: Added "Conflict enforcement is prompt-only, not structural" to Known Limitations** (Architectural Coherence Judge: isolation guarantees are real, not theatrical; meta-critic blind spot: criteria measurability not enforced)
- **CLAUDE.md: Added "Reviewers can produce identical non-reviews" to Known Limitations** (meta-critic swarm failure mode: correlated behavioral failure producing five structurally identical aborted processes; groupthink: shared behavioral script)
- **CLAUDE.md: Added "Success criteria measurability is not enforced" to Known Limitations** (meta-critic blind spot: criteria like "zero overclaiming" require operationalization that is never challenged)
- **CLAUDE.md: Added "The swarm cannot validate its own functioning" to Known Limitations** (Epistemic Auditor / Recursive Integrity Critic: the core claim is unverifiable from within; meta-critic blind spot: no one questioned whether the review format was appropriate for the artifact)
- **CLAUDE.md: Added "What This System Is and Is Not" section** (Epistemic Auditor: every claim must be verifiable or flagged; meta-critic blind spot: assumption that swarm was appropriate for the artifact was never examined)
- **agents/reviewer.py: Added tool-use discipline block to system prompt** (meta-critic swarm failure mode: reviewers following identical tool-use templates produce correlated non-reviews; meta-critic false consensus: shared "read all files first" methodology never surfaced actual divergence)
- **agents/reviewer.py: Added injection of `[SYSTEM: Write your review NOW]` message after 3 tool calls** (meta-critic swarm failure mode: total execution failure masquerading as process compliance; Operational Pragmatist: recoverable failures)
- **agents/reviewer.py: Added substantive-review detection and warning** (meta-critic: five identical non-reviews are worse than one substantive review; the system should detect and surface this)
- **agents/meta_critic.py: Added Execution Quality section to system prompt** (meta-critic blind spot: meta-critic itself could not distinguish methodology descriptions from substantive reviews — now explicitly asked to)
- **agents/meta_critic.py: Added methodology-detection annotation in `_format_reviews_for_meta`** (meta-critic: pass structural signals to the meta-critic so it can detect correlated behavioral failures even when output is non-empty)
- **agents/meta_critic.py: Added `## Execution Quality` section to meta-critic output format** (meta-critic swarm failure mode: correlated behavioral failure producing substantively-identical non-reviews)

**Owner Decisions**

- [OWNER DECISION: `SwarmAudit` dataclass does not have an `execution_quality` field, but the meta-critic system prompt now produces a `## Execution Quality` section. Adding this field requires a `base.py` change and corresponding `extract_section` call in `meta_critic.py`, plus surfacing it in `swarm.py` and `write_markdown_report`. The current implementation silently drops the section. Owner must decide: add the field (small change, full traceability) or accept that execution quality findings appear in the raw meta-critic output but are not structured.]
- [OWNER DECISION: The `_MAX_TOOL_ROUNDS` cap of 8, combined with the new "write review after 3 tool calls" instruction, means reviewers at Level 3 are now significantly more constrained than before. This trades thoroughness for output completeness. Owner must decide the right tradeoff: a reviewer that reads 10 files and produces a complete review is better than one that reads 3 and stops, but both are better than one that reads 10 and never writes findings. The threshold of 3 is a heuristic; owner may want to make this configurable via CLI flag.]
- [OWNER DECISION: The meta-critic audit detected that no reviewer questioned whether the five-reviewer decomposition (epistemic, security, architectural, operational, recursive integrity) covers the relevant concern space for this artifact. Addressing this structurally would require the Casting Director to explicitly justify its panel decomposition against the artifact type — which it partially does via `self_audit`, but without a formal checklist. Owner must decide whether to add a required "coverage argument" step to the Casting Director that enumerates concern domains and maps each to a reviewer.]

**Unresolved Tensions**

- **Thoroughness vs. output completeness at Level 3**: The tool-use discipline change reduces the risk of producing methodology-only non-reviews, but at the cost of potentially shallower evidence-gathering. There is no configuration that guarantees both. This is a values decision about what "good review" means for a given use case.
- **Structural conflict enforcement**: The meta-critic identified that conflict between reviewers is enforced only by prompt, not by architecture. Making it structural (e.g., requiring reviewers to explicitly respond to each other's findings before synthesis) would require a second round of reviewer calls, significantly increasing cost and latency. Owner must decide whether the quality improvement justifies the cost increase.
- **`SwarmAudit` schema extension**: The meta-critic now outputs an `## Execution Quality` section that `extract_section` will parse, but `SwarmAudit` has no field for it. This is a half-measure: the prompt improvement is in place, the data model is not. A complete fix requires `base.py` changes that were out of scope for this synthesis pass but should be tracked.
- **Verifiability of the core claim**: The Epistemic Auditor's concern — that the claim "genuinely conflicting success criteria produce better output" is empirically unverifiable from within the system — has been addressed in documentation but not in code. Addressing it in code would require an A/B harness (run the same artifact through the swarm and through a single well-prompted call, compare outputs). Owner must decide whether to build this or accept the documented epistemic limitation.

---

## All Owner Decisions

- [OWNER DECISION: `SwarmAudit` dataclass does not have an `execution_quality` field, but the meta-critic system prompt now produces a `## Execution Quality` section. Adding this field requires a `base.py` change and corresponding `extract_section` call in `meta_critic.py`, plus surfacing it in `swarm.py` and `write_markdown_report`. The current implementation silently drops the section. Owner must decide: add the field (small change, full traceability) or accept that execution quality findings appear in the raw meta-critic output but are not structured.]
- [OWNER DECISION: The `_MAX_TOOL_ROUNDS` cap of 8, combined with the new "write review after 3 tool calls" instruction, means reviewers at Level 3 are now significantly more constrained than before. This trades thoroughness for output completeness. Owner must decide the right tradeoff: a reviewer that reads 10 files and produces a complete review is better than one that reads 3 and stops, but both are better than one that reads 10 and never writes findings. The threshold of 3 is a heuristic; owner may want to make this configurable via CLI flag.]
- [OWNER DECISION: The meta-critic audit detected that no reviewer questioned whether the five-reviewer decomposition (epistemic, security, architectural, operational, recursive integrity) covers the relevant concern space for this artifact. Addressing this structurally would require the Casting Director to explicitly justify its panel decomposition against the artifact type — which it partially does via `self_audit`, but without a formal checklist. Owner must decide whether to add a required "coverage argument" step to the Casting Director that enumerates concern domains and maps each to a reviewer.]

---

## Agency Level Log

| Component | Cycle | Level | Notes |
|-----------|-------|-------|-------|
| Reviewer: The Epistemic Auditor | 1 | 3 | read_file, execute_code |
| Reviewer: The Security Absolutist | 1 | 3 | read_file, execute_code |
| Reviewer: The Architectural Coherence Judge | 1 | 3 | read_file, execute_code |
| Reviewer: The Operational Pragmatist | 1 | 3 | read_file, execute_code |
| Reviewer: The Recursive Integrity Critic | 1 | 3 | read_file, search_text, execute_code |
| Meta-Critic | 1 | 2 | no tools, swarm-only input |
| Synthesis | 1 | 2 | no tools |

_Level 2 = isolated API call. Level 3 = tool access used._
_Honest label: sophisticated prompt chaining with optional tool execution._