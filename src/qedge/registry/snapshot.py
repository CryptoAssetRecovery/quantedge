from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
import json
import os
import hmac
import hashlib
from datetime import datetime, timezone

from qedge.utils.hashing import content_hash_file, content_hash_json


def _canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _hmac_sha256(key: bytes, data: bytes) -> str:
    return hmac.new(key, data, hashlib.sha256).hexdigest()


def create_snapshot(ctx_obj: Dict[str, Any] | None = None, message: Optional[str] = None) -> Dict[str, Any]:
    """Create a registry snapshot file with edge file hashes and optional signature.

    Returns a dict with snapshot metadata including the output path.
    """
    ctx = ctx_obj or {}
    cfg = ctx.get("config_data") or {}
    lake_root = (cfg.get("paths", {}) or {}).get("lake_root", "data_lake")
    edges_dir = Path(lake_root) / "registry" / "edges"
    snapshots_dir = Path(lake_root) / "registry" / "snapshots"
    snapshots_dir.mkdir(parents=True, exist_ok=True)

    # Enumerate edge YAML files (if none, snapshot index is empty)
    edge_entries: List[Dict[str, str]] = []
    if edges_dir.exists():
        for p in sorted(edges_dir.rglob("*.yaml")):
            try:
                h = content_hash_file(p)
            except Exception:
                h = None  # type: ignore
            edge_entries.append({"path": str(p.relative_to(lake_root)), "sha": h or ""})

    # Build snapshot payload (pre-signature)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    base_payload: Dict[str, Any] = {
        "snapshot_id": f"snap-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        "created_ts": ts,
        "message": message,
        "lake_root": str(lake_root),
        "edges": edge_entries,
        "index_hash": content_hash_json(edge_entries) if edge_entries else content_hash_json([]),
        "sig_scheme": None,
        "signature": None,
        "sig_key_id": None,
        "count": len(edge_entries),
    }

    # Optional signing via HMAC over canonical JSON using env key
    key_env = os.getenv("QEDGE_SNAPSHOT_SIGNING_KEY")
    if key_env:
        try:
            sig = _hmac_sha256(key_env.encode("utf-8"), _canonical_json(base_payload))
            base_payload["sig_scheme"] = "hmac_sha256"
            base_payload["signature"] = sig
            base_payload["sig_key_id"] = "env:QEDGE_SNAPSHOT_SIGNING_KEY"
        except Exception:
            # leave as None
            pass

    # Write snapshot file
    out_path = snapshots_dir / f"{base_payload['snapshot_id']}.json"
    out_path.write_text(json.dumps(base_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    base_payload["snapshot_path"] = str(out_path)
    return base_payload
