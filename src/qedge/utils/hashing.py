from __future__ import annotations

"""Hashing utilities (centralized).

This module provides stable, dependency-light hashing helpers that can later
be swapped to Blake3 without touching call sites. For now we use hashlib.blake2b
with a small digest size to keep identifiers compact while remaining stable.
"""

from typing import Any, Union, Iterable
import hashlib
import json
from pathlib import Path


def _to_bytes(obj: Union[str, bytes, Any]) -> bytes:
    """Convert input to bytes using a canonical JSON representation when needed.

    - bytes: returned as-is
    - str: encoded as UTF-8
    - other: JSON-serialized with sorted keys and compact separators
    """
    if isinstance(obj, bytes):
        return obj
    if isinstance(obj, str):
        return obj.encode("utf-8")
    try:
        blob = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return blob.encode("utf-8")
    except Exception:
        # Fallback to repr for non-serializable objects
        return repr(obj).encode("utf-8")


def blake_hex(data: Union[str, bytes, Any], *, digest_size: int = 16) -> str:
    """Return a compact hex digest for data using blake2b.

    Use digest_size=16 (128 bits) by default for short, collision-resistant IDs.
    """
    buf = _to_bytes(data)
    return hashlib.blake2b(buf, digest_size=digest_size).hexdigest()


def feature_set_id(payload: Any) -> str:
    """Compute a stable feature set identifier from an identity payload.

    The payload should capture: set name, feature list, symbols, timeframes,
    policies, and target root. The identity is hashed using blake_hex with
    a compact digest.
    """
    return blake_hex(payload, digest_size=16)


# Content hashing (larger digests, suitable for content-addressed paths)

def content_hash_bytes(data: bytes, *, digest_size: int = 32) -> str:
    """Hash raw bytes using blake2b with a larger digest (default 256 bits)."""
    return hashlib.blake2b(data, digest_size=digest_size).hexdigest()

def content_hash_file(path: Union[str, Path], *, chunk_size: int = 1024 * 1024, digest_size: int = 32) -> str:
    """Hash a file's content efficiently by streaming in chunks."""
    h = hashlib.blake2b(digest_size=digest_size)
    p = Path(path)
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(chunk_size), b''):
            h.update(chunk)
    return h.hexdigest()

def content_hash_json(obj: Any, *, digest_size: int = 32) -> str:
    """Hash a Python object via canonical JSON serialization (sorted keys, compact)."""
    b = _to_bytes(obj)
    return hashlib.blake2b(b, digest_size=digest_size).hexdigest()
