# ADR-0003 — Adopt Milestone Briefs & Workstreams

Status: accepted
Date: 2025-09-12

## Context
As the project moves beyond the initial scaffolding, milestone scope and acceptance criteria benefit from a compact, discoverable plan that agents and humans can execute against without ambiguity. Existing artifacts (MILESTONES.md, progress logs) capture status and history but lack a structured per‑milestone plan.

## Decision
Introduce a "Milestone Brief" document for each milestone in `docs/milestones/` (template at `docs/templates/MILESTONE_BRIEF.md`). Prior to kickoff, author a brief capturing intent & scope, exit criteria, deliverables, dependencies, a short workstream plan, risks, and checkpoints. Link the brief from the corresponding row in `MILESTONES.md` and reference it in `progress.md` when the milestone is active.

## Consequences
- Clearer expectations and faster onboarding per milestone.
- Easier delegation to agents with unambiguous exit criteria.
- Slight process overhead at kickoff; mitigated by a lightweight template.

## Related
- AGENTS.md updated to include milestone briefs as canonical artifacts and to require a brief before milestone kickoff.
- M22 Validation Harness brief created as the first instance.

