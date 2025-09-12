from __future__ import annotations

from pathlib import Path
from typing import Any, Dict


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
    edges_dir = Path(lake_root) / "registry" / "edges"
    edges_dir.mkdir(parents=True, exist_ok=True)
    path = edges_dir / f"{edge_id}.yaml"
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

