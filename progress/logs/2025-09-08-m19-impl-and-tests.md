M19 implementation — Market feature builders

Changes
- Added feature_set_id to feature rows during materialization.
- Computed content hashes for each output and wrote content-addressed copies under `data_lake/silver/features_market/_content/<fanout>/<hash>/features.(parquet|jsonl)`.
- Enabled JSONL fallback to serialize datetimes safely (io default handler for datetime/date/time in JSON fallback).
- Wired CLI to pass feature_set_id into materialization.
- Added unit test `tests/unit/test_features_materialize_m19.py` that:
  - Runs `qedge features build --materialize` on the golden dataset.
  - Verifies canonical outputs exist for SPY and include `feature_set_id`.
  - Verifies content-addressed copies exist under `_content/`.

Files
- src/qedge/features/materialize.py (content hash + CA copy; feature_set_id output)
- src/qedge/cli/modules/features.py (pass-through feature_set_id)
- src/qedge/utils/io.py (JSON fallback handles datetime/date/time)
- tests/unit/test_features_materialize_m19.py (new)

Outcome
- Feature set materialization now writes partitioned outputs with the feature_set_id and produces content-addressed copies. CA previews already surfaced by the planner. Test suite passes.
