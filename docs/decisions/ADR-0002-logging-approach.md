# ADR-0002 — Logging approach for CLI and services

Status: accepted
Date: 2025-09-07

## Context
We need a logging approach that works for both local CLI usage and future services/flows. The plan calls for JSON lines with structlog and trace IDs to tie CLI → flow → artifact. Today the CLI uses Python's stdlib logging with a simple format and a few `extra` fields.

## Decision
Adopt a staged logging approach:
- Keep stdlib `logging` during the CLI stub phase for minimal dependencies and fast iteration.
- When implementation begins for flows/services, introduce `structlog` configured for JSON lines, with consistent field names (e.g., `event`, `level`, `ts`, `logger`, `run_id`, `edge_id`).
- Bridge compatibility by providing a thin logging adapter so existing `logger.info(..., extra=payload)` calls map to structured JSON output without code churn.

Status is now `accepted` with M13: we introduced a first Prefect flow that emits JSON logs end-to-end via the logging adapter when `QEDGE_LOG_FORMAT=json` and `structlog` is available.

## Consequences
Pros:
- Low friction now; predictable migration path later.
- JSON logs unlock easier filtering, correlation, and ingestion in observability stacks.

Cons:
- Two configurations to maintain during transition.
- Non-stdlib dependency added later.

## Alternatives Considered
- Stdlib only: simplest, but loses structure and correlation benefits.
- structlog from day one: consistent, but adds early complexity and more setup for contributors.

## References
- plan.md §0 (Logging), §2 (CLI)
- progress logs on CLI scaffolding

