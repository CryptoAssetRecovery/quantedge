from __future__ import annotations

from pathlib import PurePosixPath
from typing import Optional


def ca_path(root: str | PurePosixPath, hash_hex: str, *, leaf_name: Optional[str] = None, ext: Optional[str] = None) -> str:
    """Return a content-addressed path under root using a two-level fanout.

    Example: ca_path("/lake/silver/features_market/_sets", "abcd1234...") ->
    "/lake/silver/features_market/_sets/ab/abcd1234..." or with leaf_name/ext:
    "/.../ab/abcd1234.../features.parquet".
    """
    p = PurePosixPath(str(root)) / hash_hex[:2] / hash_hex
    if leaf_name:
        fname = leaf_name if ext is None else f"{leaf_name}.{ext.lstrip('.')}"
        p = p / fname
    return str(p)
