from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional
import shutil
import re


def _edges_dir(lake_root: str | Path) -> Path:
    p = Path(lake_root) / "registry" / "edges"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _load_yaml(path: Path) -> Dict[str, Any]:
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            data = {}
        return data
    except Exception:
        return {}


def _dump_yaml(path: Path, data: Dict[str, Any]) -> None:
    import yaml  # type: ignore

    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _edge_path(lake_root: str | Path, edge_id: str) -> Path:
    return _edges_dir(lake_root) / f"{edge_id}.yaml"


def _ensure_edge(lake_root: str | Path, edge_id: str) -> Dict[str, Any]:
    path = _edge_path(lake_root, edge_id)
    if path.exists():
        return _load_yaml(path)
    return {"edge_id": edge_id, "version": "v0", "status": "draft", "artifacts": {}}


def _append_event(data: Dict[str, Any], event: Dict[str, Any]) -> None:
    ev = data.get("events")
    if not isinstance(ev, list):
        ev = []
    ev.append(event)
    data["events"] = ev


_HEX_FANOUT_RE = re.compile(r"/(?:[0-9a-f]{2})/([0-9a-f]{16,})(?:/|$)")


def is_content_addressed_uri(uri: str) -> bool:
    """Heuristic check for content-addressed URIs based on hex fanout.

    Recognizes paths like "/root/ab/abcdef.../file" where a 2-hex directory then
    a >=16-hex directory is present.
    """
    return bool(_HEX_FANOUT_RE.search(uri))


def materialize_content_addressed_copy(
    lake_root: str | Path,
    *,
    src_path: str | Path,
    family: str,
    leaf_name: Optional[str] = None,
) -> str:
    """Copy a file into a content-addressed store under the registry artifacts.

    - family: subdirectory under `registry/artifacts/` (e.g., 'validation_reports').
    - leaf_name: optional final filename; defaults to the source filename.
    Returns the destination path as a POSIX string.
    """
    from qedge.utils.hashing import content_hash_file
    from qedge.utils.paths import ca_path
    from qedge.utils.io import ensure_dir

    src = Path(src_path)
    if not src.exists():
        raise FileNotFoundError(str(src))
    h = content_hash_file(src)
    root = Path(lake_root) / "registry" / "artifacts" / family
    name = leaf_name or src.name
    dest = Path(ca_path(root.as_posix(), h, leaf_name=name))
    ensure_dir(dest)
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    return dest.as_posix()


def update_gold_table_uri(
    lake_root: str | Path,
    *,
    edge_id: str,
    uri: str,
) -> Dict[str, Any]:
    """Update (or create) registry edge YAML with artifacts.gold_table_uri.

    - Creates minimal edge YAML if missing.
    - If gold_table_uri already set to a different value, leaves unchanged and returns status 'exists' with note.
    - Returns dict with status in {'created','updated','exists','error'} and path.
    """
    try:
        from qedge.registry.schema.read import load_edge
    except Exception:
        load_edge = None  # type: ignore
    edges_dir = _edges_dir(lake_root)
    path = _edge_path(lake_root, edge_id)
    try:
        import yaml  # type: ignore
    except Exception as e:
        return {"status": "error", "error": f"yaml_missing: {e}", "path": str(path)}

    if path.exists():
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        art = data.get("artifacts") or {}
        existing = art.get("gold_table_uri")
        if existing and existing != uri:
            return {"status": "exists", "path": str(path), "note": "gold_table_uri_immutable", "gold_table_uri": existing}
        if existing == uri:
            return {"status": "exists", "path": str(path), "gold_table_uri": existing}
        # set it
        art["gold_table_uri"] = uri
        data["artifacts"] = art
        if "edge_id" not in data:
            data["edge_id"] = edge_id
        if "version" not in data:
            data["version"] = "v0"
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return {"status": "updated", "path": str(path)}
    else:
        data = {"edge_id": edge_id, "version": "v0", "artifacts": {"gold_table_uri": uri}}
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return {"status": "created", "path": str(path)}


def set_validation_report_uri(
    lake_root: str | Path,
    *,
    edge_id: str,
    uri: str,
    require_content_addressed: bool = False,
) -> Dict[str, Any]:
    """Set artifacts.validation_report_uri if not set; enforce immutability.

    If require_content_addressed=True, rejects non content-addressed URIs.
    Returns dict with status in {'created','updated','exists','rejected','error'}.
    """
    path = _edge_path(lake_root, edge_id)
    try:
        import yaml  # type: ignore
    except Exception as e:
        return {"status": "error", "error": f"yaml_missing: {e}", "path": str(path)}

    if require_content_addressed and not is_content_addressed_uri(uri):
        return {"status": "rejected", "path": str(path), "note": "report_uri_not_content_addressed", "uri": uri}

    data = _ensure_edge(lake_root, edge_id)
    art = data.get("artifacts") or {}
    existing = art.get("validation_report_uri")
    if existing and existing != uri:
        return {"status": "exists", "path": str(path), "note": "validation_report_uri_immutable", "validation_report_uri": existing}
    if existing == uri:
        return {"status": "exists", "path": str(path), "validation_report_uri": existing}
    art["validation_report_uri"] = uri
    data["artifacts"] = art
    _dump_yaml(path, data)
    return {"status": "updated" if path.exists() else "created", "path": str(path)}


def set_status(
    lake_root: str | Path,
    *,
    edge_id: str,
    to_status: str,
    reason: Optional[str] = None,
    info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Set edge status and append an event entry.

    Event includes timestamp, from→to, optional reason and info.
    """
    from datetime import datetime, timezone

    path = _edge_path(lake_root, edge_id)
    data = _ensure_edge(lake_root, edge_id)
    cur = data.get("status")
    data["status"] = to_status
    event = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "from": cur,
        "to": to_status,
    }
    if reason:
        event["reason"] = reason
    if info:
        event.update({"info": info})
    _append_event(data, event)
    _dump_yaml(path, data)
    return {"status": "updated" if cur != to_status else "exists", "path": str(path), "from": cur, "to": to_status}
