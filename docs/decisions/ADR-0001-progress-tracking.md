# ADR-0001 — Adopt repository-wide progress tracking structure and conventions

Status: accepted
Date: 2025-09-07

## Context
This project requires durable, transparent tracking across a multi-phase build (data lake, features, miners, validation, registry, paper trading). We need a simple, file-based approach that works locally and in CI without service dependencies.

## Decision
Adopt a file-first tracking system consisting of:
- `progress.md` as the canonical high-level status ledger.
- `progress/logs/` for dated, detailed progress logs.
- `DECISIONS.md` and `docs/decisions/` for ADRs using a lightweight template.
- `MILESTONES.md` and `RISKS.md` as standing registers.
- `docs/templates/` with templates for repeatable, terse documentation.

Agents and contributors will update these artifacts at the start, during, and end of work as described in `AGENTS.md`.

## Consequences
- Pros: Lightweight, reviewable in PRs, no external services, consistent structure, easy to automate later.
- Cons: Requires manual discipline; duplication risk if not curated.

## Alternatives Considered
- Issue trackers only: good for tasks but poorer at narrative and design traceability.
- External PM tools: add friction and dependencies; less portable.

## References
- plan.md (normative implementation plan)
- README.md (technical decisions and rationale)
- docs/templates/* (log/ADR/status templates)

