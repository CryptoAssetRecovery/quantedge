from __future__ import annotations

from typing import Any, Dict, Optional
import os


def _import_mlflow():
    try:
        import mlflow  # type: ignore
        return mlflow
    except Exception:
        return None


def resolve_settings(ctx_obj: Dict[str, Any] | None = None) -> Dict[str, str]:
    ctx = ctx_obj or {}
    cfg = (ctx.get("config_data") or {}).get("mlflow") if isinstance(ctx.get("config_data"), dict) else None
    if not isinstance(cfg, dict):
        cfg = {}
    tracking_uri = cfg.get("tracking_uri") or os.getenv("MLFLOW_TRACKING_URI") or "file:./mlruns"
    experiment = cfg.get("experiment") or os.getenv("MLFLOW_EXPERIMENT_NAME") or "quantedge-default"
    return {"tracking_uri": tracking_uri, "experiment": experiment}


def ensure_experiment(mlflow, experiment_name: str) -> None:
    try:
        mlflow.set_tracking_uri(mlflow.get_tracking_uri() or mlflow.get_tracking_uri())
    except Exception:
        # Ignore; set explicitly below
        pass
    try:
        mlflow.set_experiment(experiment_name)
    except Exception:
        # Some backends require create_experiment
        try:
            mlflow.create_experiment(experiment_name)
            mlflow.set_experiment(experiment_name)
        except Exception:
            # Best-effort
            pass


def start_run(ctx_obj: Dict[str, Any] | None, action: str, *, tags: Dict[str, Any] | None = None, params: Dict[str, Any] | None = None) -> Optional[str]:
    mlflow = _import_mlflow()
    if mlflow is None:
        return None
    settings = resolve_settings(ctx_obj)
    try:
        mlflow.set_tracking_uri(settings["tracking_uri"])  # type: ignore
        ensure_experiment(mlflow, settings["experiment"])  # type: ignore
        run_name = ctx_obj.get("run_id") if isinstance(ctx_obj, dict) else None
        with mlflow.start_run(run_name=str(run_name or action)) as run:  # type: ignore
            if tags:
                try:
                    mlflow.set_tags(tags)  # type: ignore
                except Exception:
                    pass
            if params:
                try:
                    mlflow.log_params(params)  # type: ignore
                except Exception:
                    pass
            return str(run.info.run_id)
    except Exception:
        return None

