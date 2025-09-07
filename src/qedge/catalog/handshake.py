from __future__ import annotations

from pathlib import Path
from typing import Any, Dict


def catalog_summary(path: Path | str) -> Dict[str, Any]:
    """Return a minimal, non-invasive summary of a DuckDB catalog path.

    No I/O beyond filesystem metadata checks.
    """
    p = Path(path)
    exists = p.exists()
    parent_exists = p.parent.exists()
    size = None
    if exists:
        try:
            size = p.stat().st_size
        except OSError:
            size = None
    return {
        "path": str(p),
        "exists": exists,
        "parent_exists": parent_exists,
        "size_bytes": size,
    }

