from __future__ import annotations

"""Minimal registry schema models (phase 1).

Non-invasive scaffolding for M14: captures the core fields used to identify an
edge and its lifecycle status. This is intentionally small and can be expanded
in later phases without breaking call sites.
"""

from typing import Optional, Literal, List

try:  # Prefer Pydantic v2 if available
    from pydantic import BaseModel, Field
except Exception:  # pragma: no cover - fallback to lightweight shim
    class BaseModel:  # type: ignore
        def model_dump(self, *_, **__):  # minimal compatibility
            return self.__dict__

    def Field(default=None, **_):  # type: ignore
        return default


EdgeStatus = Literal[
    "draft",
    "candidate",
    "bench",
    "oos_verified",
    "canary",
    "live",
    "paused",
    "retired",
]


class Artifacts(BaseModel):
    discovery_run: Optional[str] = Field(default=None)
    validation_report_uri: Optional[str] = Field(default=None)
    gold_table_uri: Optional[str] = Field(default=None)
    mlflow_run_id: Optional[str] = Field(default=None)


class ValidationSummary(BaseModel):
    dsr: Optional[float] = Field(default=None)
    spa_p: Optional[float] = Field(default=None)
    dm_p: Optional[float] = Field(default=None)
    sharpe_oos: Optional[float] = Field(default=None)


class Edge(BaseModel):
    edge_id: str
    version: str = Field(default="v0")
    status: EdgeStatus = Field(default="draft")
    owner: Optional[str] = Field(default=None)
    tags: List[str] = Field(default_factory=list)
    artifacts: Artifacts = Field(default_factory=Artifacts)
    validation: Optional[ValidationSummary] = Field(default=None)


__all__ = [
    "Edge",
    "EdgeStatus",
    "Artifacts",
    "ValidationSummary",
]

