# Progress Log — 2025-09-07 — m12-begin-implementation

## Summary
Began M12 by integrating content-addressed previews into the features planner and manifest emission. Added identity-derived content-addressed preview URIs (two-level fanout) for planned feature partitions and ensured CLI manifests include both partitioned table paths and CA previews. Marked M12 as in_progress and created a working branch.

## Changes Since Last Update
- features/planning.py: added `targets_preview_ca` computed via `content_hash_json` over partition identity and `ca_path(<target_root>/_content, ...)`; kept existing partitioned `targets_preview`.
- cli/modules/features.py: manifest now includes both partitioned targets and CA preview URIs in `target_uris`.
- MILESTONES.md: set M12 status to `in_progress`.
- Git: created branch `feature/m12-ca-previews`.

## Plan Deltas
- None; aligns with plan.md §7 (Artifacts & hashing) to prepare content-addressed artifact routing. Previews are identity-derived until real content hashes are available post-materialization.

## Decisions
- Use blake2b (256-bit) for content previews per existing hashing utils; can swap to Blake3 later without changing call sites.

## Risks / Blockers
- None identified for this step. Future work: ensure real content hashes (rows+schema+config) are computed at write time to replace identity-derived previews.

## Next Actions
- Add unit tests for `targets_preview_ca` and `ca_path` formatting.
- Extend planners for other sets (macro/mixed) to surface CA previews similarly.
- Optionally include CA preview URIs in `write_manifest` for materialize step as well.
- Consider a helper to compute CA roots from table contracts to centralize conventions.


## Additional Updates (2025-09-07)
- Added unit tests for ca_path and targets_preview_ca; full test suite passes under venv.
- Established project-local venv (.venv) and editable install with dev deps for testing.
