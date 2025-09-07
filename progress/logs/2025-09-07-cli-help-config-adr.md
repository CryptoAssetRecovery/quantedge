# Progress Log — 2025-09-07 — cli-help-config-adr

## Summary
Added comprehensive CLI help coverage tests, introduced a Makefile target to run the entire test suite, implemented a minimal YAML config loader into the CLI context (no side effects), and drafted an ADR proposing the logging approach transition from stdlib to structlog.

## Changes Since Last Update
- Tests: new `tests/unit/test_cli_help.py` covering `--help` for top-level, all groups, and subcommands.
- Makefile: added `test-all` target to run `pytest -q` across the whole suite.
- CLI: minimal, optional YAML parse in `qedge.cli.main` that injects `config_data` into `ctx.obj` when available; gracefully skips if PyYAML is not installed.
- ADR: added `docs/decisions/ADR-0002-logging-approach.md` (status: proposed) and indexed it in `DECISIONS.md`.

## Changes (continued)
- Dependencies: added `pyyaml>=6.0` to `pyproject.toml` project dependencies.
- CLI: added lightweight validators — warn on missing top-level config keys (`project, paths, mlflow, runtime, logging`) and when catalog parent dir is absent; warnings are also exposed via `ctx.obj['warnings']`.
- README: expanded CLI help examples and documented `make test-all`.

## Plan Deltas
No deviation from `plan.md`. Config parsing is read-only and optional, consistent with the scaffold phase.

## Decisions
- ADR-0002 proposed: staged logging (stdlib now, structlog JSON later with adapter).

## Risks / Blockers
- PyYAML is not yet a dependency; config parsing is best-effort. Risk of silent skips mitigated by debug-level log and explicit `config_data` absence in context.

## Next Actions
- Consider adding `pyyaml` to dependencies once config usage expands beyond presence checks.
- Begin drafting minimal context validators (no side effects) for `catalog` path and `config` shape.
- Expand README with `make test-all` and help examples.

## Next Actions (updated)
- Add unit tests for config parsing/validator warnings.
- Consider structlog adapter scaffolding after first non-trivial flow.
