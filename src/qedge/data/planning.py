from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import date


@dataclass
class IngestPlan:
    action: str
    provider: Optional[str]
    base_url: Optional[str]
    key_env: Optional[str]
    since: Optional[str]
    universe: Optional[str]
    symbols: List[str]
    timeframe: Optional[str]
    lake_root: str
    target_root: str
    partition_pattern: str
    notes: List[str]
    estimated_days: Optional[int]
    estimated_calls: Optional[int]
    rate_limit_per_min: Optional[int] | None = None
    recommended_chunk_days: Optional[int] | None = None
    estimated_runtime_min: Optional[float] | None = None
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


def compute_ingest_plan(
    ctx_obj: Dict[str, Any],
    provider: Optional[str],
    since: Optional[str],
    universe: Optional[str],
    symbols: Optional[str],
    timeframe: Optional[str],
    configs_dir: Path | str = Path("configs"),
) -> IngestPlan:
    notes: List[str] = []

    cfg_data = ctx_obj.get("config_data") or {}
    lake_root = (
        cfg_data.get("paths", {}).get("lake_root") if isinstance(cfg_data, dict) else None
    ) or "data_lake"

    providers = _read_yaml(Path(configs_dir) / "data" / "providers.yaml").get(
        "providers", {}
    )
    symbols_cfg = _read_yaml(Path(configs_dir) / "data" / "symbols.yaml").get(
        "universes", {}
    )

    base_url: Optional[str] = None
    key_env: Optional[str] = None
    rate_limit_per_min: Optional[int] = None
    if provider and provider in providers:
        prov = providers[provider] or {}
        base_url = prov.get("base_url")
        key_env = prov.get("key_env")
        try:
            rl = prov.get("rate_limit_per_min")
            rate_limit_per_min = int(rl) if rl is not None else None
        except Exception:
            rate_limit_per_min = None
        if prov.get("enabled") is False:
            notes.append(f"Provider {provider} is disabled in config")
    elif provider:
        notes.append(f"Provider {provider} not found in providers config")

    resolved_symbols: List[str] = []
    if symbols:
        resolved_symbols = [s.strip() for s in symbols.split(",") if s.strip()]
    elif universe and universe in symbols_cfg:
        uni = symbols_cfg[universe] or {}
        resolved_symbols = list(uni.get("symbols", []))
        # If timeframe not specified, prefer universe default
        if not timeframe:
            tfs = uni.get("timeframes") or []
            timeframe = tfs[0] if tfs else timeframe
    else:
        notes.append("No symbols or known universe provided")

    target_root = f"{lake_root}/raw"
    partition_pattern = "provider={provider}/asset_class=*/symbol=*/date=YYYY-MM-DD"

    # Heuristic estimates
    estimated_days: Optional[int] = None
    estimated_calls: Optional[int] = None
    recommended_chunk_days: Optional[int] = None
    estimated_runtime_min: Optional[float] = None
    try:
        if since:
            since_dt = date.fromisoformat(since)
            today = date.today()
            delta = (today - since_dt).days + 1
            estimated_days = max(0, delta)
            # Simple heuristic: daily ⇒ ~1 call/symbol; intraday ⇒ ~days calls/symbol
            if timeframe == "1d":
                estimated_calls = len(resolved_symbols) if resolved_symbols else None
            elif timeframe in {"1h", "5min", "1min"}:
                estimated_calls = (
                    len(resolved_symbols) * estimated_days if resolved_symbols else None
                )
            else:
                estimated_calls = len(resolved_symbols) if resolved_symbols else None
            # Recommend chunking window based on timeframe
            if timeframe in {"1h", "5min", "1min"}:
                # Shorter bars → smaller day chunks to respect rate limits
                if estimated_days and estimated_days > 0:
                    # Base heuristic: 5 days for 1h, 2 days for 5min, 1 day for 1min
                    if timeframe == "1h":
                        recommended_chunk_days = 5
                    elif timeframe == "5min":
                        recommended_chunk_days = 2
                    else:
                        recommended_chunk_days = 1
            else:
                # Daily endpoints usually tolerant to larger ranges
                recommended_chunk_days = estimated_days or 30
        else:
            notes.append("No --since provided; estimates omitted")
    except Exception:
        notes.append("Invalid --since date; expected YYYY-MM-DD")

    from qedge.utils.hashing import content_hash_json
    identity_payload = {
        "provider": provider,
        "since": since,
        "universe": universe,
        "symbols": resolved_symbols,
        "timeframe": timeframe,
        "lake_root": lake_root,
        "target_root": target_root,
    }
    try:
        plan_hash_val = content_hash_json(identity_payload)
    except Exception:
        plan_hash_val = None

    plan = IngestPlan(
        action="ingest",
        provider=provider,
        base_url=base_url,
        key_env=key_env,
        since=since,
        universe=universe,
        symbols=resolved_symbols,
        timeframe=timeframe,
        lake_root=lake_root,
        target_root=target_root,
        partition_pattern=partition_pattern,
        notes=notes,
        estimated_days=estimated_days,
        estimated_calls=estimated_calls,
        rate_limit_per_min=rate_limit_per_min,
        recommended_chunk_days=recommended_chunk_days,
        estimated_runtime_min=(
            float(estimated_calls) / float(rate_limit_per_min)
            if (estimated_calls and rate_limit_per_min and rate_limit_per_min > 0)
            else None
        ),
        plan_hash=plan_hash_val,
    )
    return plan
