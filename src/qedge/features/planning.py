from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from qedge.catalog.registry import table_path
from qedge.utils.paths import ca_path
import json
from qedge.utils.hashing import feature_set_id, content_hash_json


DEFAULT_MARKET_FEATURES = ["ret_1", "ret_5", "rv_20", "dd_60", "z_20"]
DEFAULT_MACRO_FEATURES = ["delta_std", "event_dummy"]
DEFAULT_MIXED_FEATURES = []  # MIDAS/U-MIDAS placeholders


@dataclass
class FeatureBuildPlan:
    action: str
    set: str
    features: List[str]
    universe: Optional[str]
    symbols: List[str]
    timeframes: List[str]
    lake_root: str
    target_root: str
    total_partitions: int
    targets_preview: List[str]
    targets_preview_ca: List[str]
    notes: List[str]
    feature_set_id: Optional[str] | None = None
    artifact_preview_path: Optional[str] | None = None
    plan_hash: Optional[str] | None = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _read_yaml(path: Path) -> Dict[str, Any]:
    try:
        import yaml  # type: ignore

        if not path.exists():
            return {}
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def compute_feature_build_plan(
    ctx_obj: Dict[str, Any],
    set: str,
    timeframes: Optional[str],
    universe: Optional[str],
    configs_dir: Path | str = Path("configs"),
) -> FeatureBuildPlan:
    notes: List[str] = []
    cfg_data = ctx_obj.get("config_data") or {}
    lake_root = (
        cfg_data.get("paths", {}).get("lake_root") if isinstance(cfg_data, dict) else None
    ) or "data_lake"

    universes = _read_yaml(Path(configs_dir) / "data" / "symbols.yaml").get(
        "universes", {}
    )

    # Resolve symbols and timeframes
    symbols: List[str] = []
    tfs: List[str] = []
    if universe and universe in universes:
        uni = universes[universe] or {}
        symbols = list(uni.get("symbols", []))
        tfs = list(uni.get("timeframes", []))
    else:
        if universe:
            notes.append(f"Universe {universe} not found; proceeding without symbols/timeframes")

    if timeframes:
        tfs = [x.strip() for x in timeframes.split(",") if x.strip()]
    if not tfs:
        tfs = ["1d"]

    # Feature set selection (scaffold)
    features: List[str]
    if set == "market":
        features = DEFAULT_MARKET_FEATURES[:]
    elif set == "macro":
        features = DEFAULT_MACRO_FEATURES[:]
    elif set == "mixed":
        features = DEFAULT_MIXED_FEATURES[:]
    elif set == "all":
        features = DEFAULT_MARKET_FEATURES[:]
    else:
        features = []
        notes.append(f"Unknown set {set}; no features planned")

    # Construct targets preview (first few partitions) without IO
    target_root = table_path(lake_root, "silver", "features_market")
    partitions: List[str] = []
    for sym in symbols[:3]:
        for tf in tfs[:2]:
            partitions.append(
                table_path(
                    lake_root, "silver", "features_market", {"symbol": sym, "timeframe": tf, "dt": "…"}
                )
            )

    total_partitions = len(symbols) * len(tfs) if symbols and tfs else 0

    # Feature-set hash (stable, content-derived; placeholder implementation)
    identity_payload = {
        "set": set,
        "features": features,
        "symbols": symbols,
        "timeframes": tfs,
        "asof_policy": "backward",
        "target_root": target_root,
    }
    try:
        fsid = feature_set_id(identity_payload)
    except Exception:
        fsid = None

    # Content-addressed artifact preview (metadata bucket for the set)
    artifact_preview: Optional[str] = None
    if fsid:
        artifact_preview = ca_path(f"{target_root}/_sets", fsid)

    # Plan hash (identity-level) for reproducibility tracking
    try:
        ph = content_hash_json(identity_payload)
    except Exception:
        ph = None

    # Content-addressed targets preview (identity-derived hash per example partition)
    ca_previews: List[str] = []
    if symbols and tfs:
        for sym in symbols[:3]:
            for tf in tfs[:2]:
                ident = {
                    "table": "silver.features_market",
                    "symbol": sym,
                    "timeframe": tf,
                    "dt": "…",
                    "feature_set_id": fsid,
                }
                try:
                    h = content_hash_json(ident)
                    ca_previews.append(
                        ca_path(f"{target_root}/_content", h, leaf_name="features", ext="parquet")
                    )
                except Exception:
                    # Non-fatal during planning
                    pass

    return FeatureBuildPlan(
        action="features.build",
        set=set,
        features=features,
        universe=universe,
        symbols=symbols,
        timeframes=tfs,
        lake_root=lake_root,
        target_root=target_root,
        total_partitions=total_partitions,
        targets_preview=partitions,
        targets_preview_ca=ca_previews,
        notes=notes,
        feature_set_id=fsid,
        artifact_preview_path=artifact_preview,
        plan_hash=ph,
    )
