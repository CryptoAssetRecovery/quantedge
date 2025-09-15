# Risk Register

Track project risks with owners and mitigations. Update as new information emerges.

| ID | Risk | Likelihood | Impact | Owner | Mitigation | Status | Review Date |
| -- | ---- | ---------- | ------ | ----- | ---------- | ------ | ----------- |
| R01 | Provider rate limits may slow ingest | medium | medium | TBA | Backoff/retry policy; cache; schedule windows | planned | TBA |
| R02 | As-of correctness complexity in joins | medium | high | TBA | Strict backward ASOF policies; golden tests | planned | TBA |
| R03 | GPU toolchain variability for SCAMP | low | medium | TBA | Isolate in optional image; CPU fallback paths | planned | TBA |
| R04 | Test contamination from default data_lake state | medium | low | TBA | Prefer per-test lake_root; make CLI idempotent for no-op transitions | planned | 2025-09-20 |
