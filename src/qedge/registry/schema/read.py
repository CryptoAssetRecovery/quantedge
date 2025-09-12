from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from .models import Edge


def load_edge(path: str | Path) -> Edge | Dict[str, Any]:
    """Load an edge YAML file and return an Edge model when possible.

    If PyYAML or Pydantic are unavailable, returns the parsed dict for callers
    to handle. This keeps CLI behavior stable in minimal environments.
    """
    p = Path(path)
    data: Dict[str, Any]
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            data = {"raw": data}
    except Exception:
        # No YAML available; treat as empty edge
        data = {}
    try:
        return Edge(**data)
    except Exception:
        return data


__all__ = ["load_edge"]

