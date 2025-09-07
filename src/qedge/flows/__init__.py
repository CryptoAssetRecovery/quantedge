from __future__ import annotations
"""Prefect flow scaffolds (optional).

This module defines minimal flows when Prefect is available. When not installed,
imports are no-ops so the rest of the codebase remains functional.
"""

try:
    from .basic import *  # noqa: F401,F403
except Exception:  # pragma: no cover
    # Prefect not installed or other import-time issues: ignore in scaffolding phase
    pass
