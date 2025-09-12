from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional


def _read_yaml(path: Path) -> Dict[str, Any]:
    """Best-effort YAML reader returning a mapping or {}.

    Keeps runtime optional (no hard dependency on PyYAML). On any error,
    returns an empty mapping to preserve CLI stability in scaffolding phases.
    """
    try:
        import yaml  # type: ignore

        if not path.exists():
            return {}
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_costs_profile(
    *,
    configs_dir: Path | str = Path("configs"),
    profile_name: Optional[str] = None,
    global_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Load a costs profile from configs/validation/costs.yaml.

    - Determines profile_name in this order: explicit arg → global_config["costs_profile"] → "default".
    - Returns a dict with keys: profile_name, profile (mapping), source_path.
    - If YAML parsing fails or profile not found, returns profile={} with name resolution applied.
    """
    cfgs = Path(configs_dir)
    src = cfgs / "validation" / "costs.yaml"
    profiles = _read_yaml(src).get("profiles", {}) if src.exists() else {}

    resolved_name = (
        profile_name
        or (global_config.get("costs_profile") if isinstance(global_config, dict) else None)
        or "default"
    )

    profile = profiles.get(resolved_name, {}) if isinstance(profiles, dict) else {}
    if not isinstance(profile, dict):
        profile = {}

    return {
        "profile_name": resolved_name,
        "profile": profile,
        "source_path": str(src),
    }

