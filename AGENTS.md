# Agent Guidance: Long-Term Progress Tracking

This file governs how agents and contributors track project-wide progress for the QuantEdge edge-mining system. Its scope is the entire repository.

## Objectives
- Maintain a single, durable record of progress visible to both humans and agents.
- Ensure design/plan changes are explicit (via ADRs) and traceable to commits.
- Keep status and next steps obvious at all times.

## Canonical Tracking Artifacts
- `progress.md` (root): Rolling status overview and links to detailed logs.
- `progress/logs/` (dir): Dated progress entries using the provided template.
- `DECISIONS.md` + `docs/decisions/`: Architecture Decision Records (ADRs) and index.
- `MILESTONES.md`: High-level deliverables, owners, target dates, and status.
- `RISKS.md`: Risk register (likelihood, impact, mitigation, owner, status).
- `docs/templates/`: Templates for logs, ADRs, meeting notes, status reports.
 - `docs/milestones/`: Milestone Briefs (one file per milestone) with intent, exit criteria, and a short execution plan.

## Update Protocol (Always Do This)
1) Start of work
   - If a new stream of work begins, create a dated log under `progress/logs/` using `docs/templates/PROGRESS_LOG.md`.
   - Summarize intent, scope, acceptance criteria, and the plan you will follow.

2) During work
   - Append concise updates to the same dated log (timestamps encouraged).
   - If a non-trivial decision is made or the plan deviates from `plan.md`, add an ADR in `docs/decisions/` using the template, then link it from the log and `DECISIONS.md`.
   - If new risks emerge, update `RISKS.md` and reference the log entry.

3) End of work (or day)
   - Update the “Latest Update”, “Next Steps”, and “Completed” sections in `progress.md`.
   - If any milestone moved state, update `MILESTONES.md`.

Milestone kickoff (additional requirement)
- Before starting any milestone, add a Milestone Brief to `docs/milestones/` using `docs/templates/MILESTONE_BRIEF.md` and link it from the corresponding row in `MILESTONES.md`.

## Status & Naming Conventions
- Status values: `planned`, `in_progress`, `blocked`, `completed`, `deferred`.
- Log filenames: `progress/logs/YYYY-MM-DD-short-title.md` (UTC date).
- ADR filenames: `docs/decisions/ADR-XXXX-title.md` (monotonic, zero-padded).
 - Milestone briefs: `docs/milestones/MXX-Title-Case-With-Dashes.md` (e.g., `M22-Validation-Harness.md`).

## Change Control
- `plan.md` is normative. Any material deviation requires an ADR.
- ADRs should be short: context → decision → consequences → status (`proposed|accepted|deprecated|superseded`).
- Link related commits/PRs in logs and ADRs when available.

## What To Record (minimum)
- Progress logs: summary, changes since last update, plan deltas, decisions, risks/blockers, next actions.
- Milestones: deliverable definition, owner, target date, exit criteria, and current status.
- Risks: description, likelihood/impact, mitigation, owner, review date, and status.
 - Milestone briefs: intent & scope, exit/acceptance criteria, deliverables, dependencies, phased plan (workstreams), and checkpoints.

## Collaboration Notes
- Prefer small, frequent updates over large, infrequent ones.
- Keep entries terse and scannable; use the templates.
- Do not mix implementation detail here; link to code/commits or `plan.md` sections.

## Precedence
- Direct instructions from a maintainer or task prompt override this file.
- If multiple AGENTS.md files exist deeper in the tree, the more specific one governs that subtree.

## Initial Setup Completed
- This repository includes: `progress.md`, templates under `docs/templates/`, a decisions index `DECISIONS.md`, and seed ADR `ADR-0001` establishing this tracking approach.
