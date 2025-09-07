from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import json
import os
import uuid


DEFAULT_MANIFEST_DIR = Path("data_lake/registry/manifests")


def derive_run_id(ctx_obj: Dict[str, Any] | None = None) -> str:
    """Return an explicit run_id from context or generate a deterministic-ish one.

    Generation uses UTC timestamp + short uuid to avoid collisions while keeping
    it readable in logs and file names.
    """
    ctx = ctx_obj or {}
    if isinstance(ctx, dict) and ctx.get("run_id"):
        return str(ctx["run_id"])  # honor user-supplied run id
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    short = uuid.uuid4().hex[:8]
    return f"dryrun-{ts}-{short}"


def write_manifest(
    *,
    action: str,
    inputs: Dict[str, Any] | List[Any] | None,
    targets: List[str] | None,
    ctx_obj: Dict[str, Any] | None = None,
    target_root: Optional[str] = None,
    base_dir: Path | str = DEFAULT_MANIFEST_DIR,
    start_ts: Optional[str] = None,
    end_ts: Optional[str] = None,
    source_uris: Optional[list[str]] = None,
    target_uris: Optional[list[str]] = None,
    duration_ms: Optional[int] = None,
) -> Path:
    """Write a minimal manifest.json for dry-run planning.

    - base_dir: manifests are written under data_lake/registry/manifests by default.
      The file name is <action>.<run_id>.json.
    - inputs: free-form list or dict capturing the relevant inputs
    - targets: list of target URIs (can be a preview)
    - target_root: optional root path where outputs would be written (recorded for context)
    """
    run_id = derive_run_id(ctx_obj)
    manifest = {
        "run_id": run_id,
        "action": action,
        "ts": datetime.now(timezone.utc).isoformat(),
        "inputs": inputs if inputs is not None else {},
        "targets": targets if targets is not None else [],
        "target_root": target_root,
        # Explicit source/target URIs (optional, for plan transparency)
        "source_uris": source_uris or [],
        "target_uris": target_uris or (targets or []),
        # Placeholders for plan.md §7 fields (to be enriched later)
        "start_ts": start_ts,
        "end_ts": end_ts,
        "duration_ms": duration_ms,
        "git_commit": os.getenv("GIT_COMMIT"),
        "container_hash": os.getenv("CONTAINER_HASH"),
    }
    out_dir = Path(base_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{action}.{run_id}.json"
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path
