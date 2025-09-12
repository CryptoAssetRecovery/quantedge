# Progress Log — 2025-09-10 — m21-refinements

## Summary
Implemented deferred improvements for M21 behind flags to preserve base behavior: intrabar barrier checks with tie policy, EWMA volatility estimator, strict Pandera schema (optional), and partitioned label outputs. CLI extended accordingly and tests added.

## Changes Since Last Update
- Intrabar barriers: `compute_triple_barrier(..., highs, lows, use_intrabar, tie_policy)`.
- EWMA vol: `vol_estimator=std|ewma` + `ewma_span`; helper `_ewma_sigma`.
- Strict schema: `validate_labels_schema_pandera()` and CLI `--strict-schema` flag.
- Partitioned outputs: `write_labels(..., mode='single|partitioned|both')` with `gold/<edge>/labels/symbol=.../timeframe=.../dt=...` layout.
- CLI flags: `--use-intrabar`, `--tie-policy`, `--vol-estimator`, `--ewma-span`, `--output-layout`, `--calibrate/--apply-calibration`.
- Calibration helper: `suggest_barriers(...)` for quick multiplier suggestions.
- Tests: intrabar tie behavior and partitioned output path; discovery e2e remains green.

## Decisions
- Keep single-file output as default; partitioned available via flag.
- Strict schema is opt-in to avoid forcing extra deps by default.

## Next Actions
- If desired, flip default output to partitioned via ADR; otherwise keep as-is.
- Expand calibration to use forward path-dependent logic and IS metrics when M22 is ready.

