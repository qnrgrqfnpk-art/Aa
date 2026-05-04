# Review Swarm

A CLI tool for multi-cycle adversarial AI review. Any input — text, code,
document, decision, plan — is put through a panel of AI agents with genuinely
conflicting success criteria, a meta-critic that audits the swarm itself, and
a synthesis agent that produces a concretely improved version.

## Structure

- `swarm.py` — CLI entrypoint (argparse), cycle management, output formatting
- `agents/base.py` — data models, API client, shared utilities
- `agents/casting_director.py` — dynamic panel selection with self-audit
- `agents/reviewer.py` — individual reviewer agent with tool-use loop
- `agents/meta_critic.py` — swarm auditor (reviews the swarm, not the thing)
- `agents/synthesis.py` — integrates all findings into improved version
- `tools/executor.py` — subprocess-based code execution tool
- `tools/file_reader.py` — filesystem file reading tool (project-root confined)
- `tools/searcher.py` — grep-style text search tool (project-root confined)

## Usage

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...

# Review a file (2 cycles, Level 3)
python swarm.py myfile.txt --cycles 2 --level 3

# Review a directory (code review)
python swarm.py . --cycles 3 --output report.md --level 3

# Review from stdin
echo "Should we rewrite in Rust?" | python swarm.py -

# Self-review (what the system was built to do)
python swarm.py . --cycles 3 --output swarm_self_review.md --level 3
```

## Agency Levels

- **Level 2**: Isolated API calls per agent, no shared state between reviewers.
  Real divergence possible. No tool access — safe for untrusted input.
  Honest label: "sophisticated prompt chaining."
- **Level 3**: Level 2 + tool access for reviewers (read_file, execute_code,
  search_text). Agents can test their own recommendations. **Do not use with
  untrusted content** — see Security Warning below.
- **Level 4**: Level 3 + Casting Director uses a persona library to dynamically
  instantiate and justify its panel selection.

The system logs which level each component actually operated at based on tools
used — not what was offered. Honesty over overclaiming.

## Data Flow

```
Input
 └─> CastingDirector → Panel [Persona × N]
      └─> Reviewer × N (isolated, parallel-capable)
           └─> MetaCritic (receives reviews only, not the thing)
                └─> Synthesis → ImprovedThing + OwnerDecisions
                     └─> [next cycle with rotated panel]
```

## Model

Default: `claude-sonnet-4-6`. Override with `--model`.

## Security Warning

**Level 3 (`execute_code`) grants unsandboxed shell access.** This is
intentional for reviewing your own code but dangerous for untrusted input.

Confirmed attack surface at Level 3:
- `execute_code`: Full shell access, 30-second timeout only. No network
  isolation, no memory limits, no filesystem confinement.
- `read_file` / `search_text`: Confined to the project root (CWD at launch),
  but the subprocess spawned by `execute_code` is not.
- **Prompt injection**: Reviewed content is sent to an LLM that is instructed
  to call tools. A document containing adversarial instructions could cause
  the reviewer to execute attacker-controlled code. `<untrusted_content>`
  tagging raises the bar but is not a complete mitigation.

**Use `--level 2` for any untrusted or externally-sourced input.**

## Known Limitations

- **Same underlying model**: All agents use the same model (claude-sonnet-4-6).
  "Genuine conflict" between personas means different prompts with different
  success criteria, not different models with different training. Divergence
  is real but bounded by shared model priors.
- **Correlated failure mode**: Reviewers using tools can stall in the tool-use
  loop (hitting `_MAX_TOOL_ROUNDS` or running out of context), causing multiple
  reviewers to produce empty output simultaneously. When this happens, the
  swarm functions as a single-reviewer system while appearing to be N reviewers.
  The system warns when a majority of the panel produces empty output.
- **Synthesis output drift**: Each cycle, synthesis output replaces the original
  input. For large or complex artifacts, synthesis may grow the context
  significantly. The system warns when synthesis output exceeds 3× the original.
- **No pre-execution cost estimate**: A 3-cycle Level 3 review of a medium
  codebase can consume 500k–1M+ tokens across 20+ API calls. No budget guard
  or pre-flight estimate is implemented.
- **The core claim is empirically difficult to verify**: Whether isolated
  contexts with conflicting success criteria produce demonstrably better output
  than a single well-prompted call is a design question this system cannot
  answer about itself without external A/B evaluation.
- **Conflict enforcement is prompt-only, not structural**: The "genuinely
  conflicting success criteria" property is requested in the Casting Director
  prompt and in each reviewer prompt. It is not architecturally enforced.
  Whether isolated prompts with different success criteria produce genuine
  divergence or correlated outputs dressed as divergence cannot be verified
  from within the system.
- **Reviewers can produce identical non-reviews**: Reviewers sharing the same
  model can produce five structurally identical aborted processes
  ("I'll examine X... Now let me probe Y...") delivering no findings. The system
  detects this (missing `##` section headers) and warns, but cannot prevent it.
- **Success criteria measurability is not enforced**: Criteria like "zero
  overclaiming" or "isolation guarantees are real, not theatrical" are stated
  as binary pass/fail but require significant interpretive work to operationalise.
  The Casting Director is not asked to verify that its chosen criteria are
  testable.
- **The swarm cannot validate its own functioning**: The meta-critic reviews
  the swarm but has no ground truth. The synthesis produces "improved versions"
  with no mechanism to verify improvement. Self-review is useful but not
  authoritative.
