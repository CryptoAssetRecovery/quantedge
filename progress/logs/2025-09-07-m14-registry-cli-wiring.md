# Progress Log — 2025-09-07 — m14-registry-cli-wiring

## Summary
Wired registry CLI read-only paths to the new schema loader. `registry list` now enumerates edge YAMLs (if present). `registry show` resolves and attempts to parse the edge YAML using the Pydantic model (fallback to dict). `registry diff` attempts to load left/right and echoes basic surface keys.

## Changes Since Last Update
- Updated `registry.list` to discover `lake_root/registry/edges/*.yaml` and echo `items` with paths.
- Updated `registry.show` to compute `edge_path`, include `exists`, and attach parsed `edge` payload via `qedge.registry.schema.load_edge`.
- Updated `registry.diff` to attempt loading left/right based on `edge_id` and `--other-id|--file` and include `left`/`right` dicts.
- All changes are non-mutating; still emit manifests per M10.

## Plan Deltas
- None. Aligns with M14 phase 1 scope.

## Decisions
- No ADR required; non-material wiring to schema layer.

## Risks / Blockers
- No sample edge YAMLs yet; real parsing exercised once examples are added.

## Next Actions
- Add a sample edge YAML under `data_lake/registry/edges/` for smoke tests.
- Add unit tests to assert `registry show` includes `edge_path`, `exists`, and returns a mapping for `edge` when file exists.

