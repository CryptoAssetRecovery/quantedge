from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple, Optional
from datetime import datetime, timezone
import json

from qedge.utils.io import read_records_parquet_or_jsonl


def _read_fold_metrics(dir_path: Path) -> List[Dict[str, Any]]:
    """Read per-fold metric rows only (exclude auxiliary series like -returns).

    Accepts both Parquet and JSONL; filters files whose stem includes "-returns".
    """
    rows: List[Dict[str, Any]] = []
    if not dir_path.exists():
        return rows
    for part in sorted(dir_path.glob("fold=*.*")):
        # Skip per-fold returns files and other auxiliaries
        if "-returns" in part.stem:
            continue
        recs = read_records_parquet_or_jsonl(part)
        # Only keep rows that look like metric rows
        for r in recs:
            if any(k in r for k in ("dsr_prob", "spa_p", "dm_p")):
                rows.append(r)
    return rows


def _aggregate_medians(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    import statistics as _stats

    dsr_vals = [float(r.get("dsr_prob", 0.0) or 0.0) for r in rows]
    spa_vals = [float(r.get("spa_p", 1.0) or 1.0) for r in rows]
    dm_vals = [float(r.get("dm_p", 1.0) or 1.0) for r in rows]
    pos_rates = [float(r.get("pos_rate", 0.0) or 0.0) for r in rows]
    neg_rates = [float(r.get("neg_rate", 0.0) or 0.0) for r in rows]
    return {
        "dsr_prob_median": (_stats.median(dsr_vals) if dsr_vals else 0.0),
        "spa_p_median": (_stats.median(spa_vals) if spa_vals else 1.0),
        "dm_p_median": (_stats.median(dm_vals) if dm_vals else 1.0),
        "pos_rate_median": (_stats.median(pos_rates) if pos_rates else 0.0),
        "neg_rate_median": (_stats.median(neg_rates) if neg_rates else 0.0),
    }


def _gate_decisions(
    med: Dict[str, float],
    thresholds: Dict[str, float] | None,
) -> Tuple[bool, Dict[str, Any]]:
    thr = thresholds or {}
    dsr_min = float(thr.get("dsr_min", 0.1) or 0.1)
    spa_alpha = float(thr.get("spa_alpha", 0.05) or 0.05)
    dm_alpha = float(thr.get("dm_alpha", 0.05) or 0.05)
    dsr_med = float(med.get("dsr_prob_median", 0.0) or 0.0)
    spa_med = float(med.get("spa_p_median", 1.0) or 1.0)
    dm_med = float(med.get("dm_p_median", 1.0) or 1.0)
    meets = (dsr_med >= dsr_min) and (spa_med <= spa_alpha) and (dm_med <= dm_alpha)
    info: Dict[str, Any] = {
        "thresholds": {"dsr_min": dsr_min, "spa_alpha": spa_alpha, "dm_alpha": dm_alpha},
    }
    if not meets:
        reasons: List[str] = []
        if dsr_med < dsr_min:
            reasons.append("dsr_prob_below_min")
        if spa_med > spa_alpha:
            reasons.append("spa_p_above_alpha")
        if dm_med > dm_alpha:
            reasons.append("dm_p_above_alpha")
        info["reasons"] = reasons
    return meets, info


def _load_report_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        obj = json.loads(Path(path).read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _compute_deltas(cur: Dict[str, float], base: Dict[str, float]) -> Dict[str, Dict[str, Any]]:
    keys = [
        "dsr_prob_median",
        "spa_p_median",
        "dm_p_median",
        "pos_rate_median",
        "neg_rate_median",
    ]
    out: Dict[str, Dict[str, Any]] = {}
    for k in keys:
        c = float(cur.get(k, 0.0) or 0.0)
        b = float(base.get(k, 0.0) or 0.0)
        d = c - b
        improved: Optional[bool]
        if k == "dsr_prob_median":
            improved = c >= b
        elif k in ("spa_p_median", "dm_p_median"):
            improved = c <= b
        else:
            improved = None
        out[k] = {"current": c, "baseline": b, "delta": d, "improved": improved}
    return out


def write_html_report(
    out_dir: str | Path,
    *,
    title: str = "Validation Report",
    thresholds: Dict[str, float] | None = None,
    edge_id: str | None = None,
    include_plots: bool = False,
    baseline_medians: Dict[str, float] | None = None,
    baseline_meta: Dict[str, Any] | None = None,
) -> str:
    p = Path(out_dir)
    rows = _read_fold_metrics(p)
    if not rows:
        # Create a placeholder report
        html = f"""
        <html><head><meta charset='utf-8'><title>{title}</title></head>
        <body>
        <h1>{title}</h1>
        <p>No fold metrics found in {p}</p>
        </body></html>
        """
    else:
        # Aggregate simple stats
        med = _aggregate_medians(rows)
        passed, gate_info = _gate_decisions(med, thresholds)
        dsr_med = med["dsr_prob_median"]
        spa_med = med["spa_p_median"]
        dm_med = med["dm_p_median"]
        pr_med = med["pos_rate_median"]
        nr_med = med["neg_rate_median"]
        thr = gate_info.get("thresholds", {})
        dsr_min = thr.get("dsr_min")
        spa_alpha = thr.get("spa_alpha")
        dm_alpha = thr.get("dm_alpha")
        html = f"""
        <html><head><meta charset='utf-8'><title>{title}</title>
        <style>
        body {{ font-family: Arial, sans-serif; margin: 1.5rem; }}
        table {{ border-collapse: collapse; }}
        th, td {{ border: 1px solid #ccc; padding: 4px 8px; }}
        .good {{ color: #0a0; }} .warn {{ color: #a60; }} .bad {{ color: #a00; }}
        .badge {{ display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 12px; }}
        .pass {{ background-color: #e6ffed; color: #006d32; border: 1px solid #acf2bd; }}
        .fail {{ background-color: #ffeef0; color: #86181d; border: 1px solid #fdaeb7; }}
        .meta {{ color: #555; font-size: 12px; }}
        </style>
        </head>
        <body>
        <h1>{title}</h1>
        <p class="meta">Edge: {edge_id or ''} — Folds: {len(rows)} — Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%SZ')}</p>
        <h3>Decision</h3>
        <p>
          Result: <span class="badge {'pass' if passed else 'fail'}">{'PASS' if passed else 'FAIL'}</span>
        </p>
        <p class="meta">Thresholds — DSR ≥ {dsr_min:.3f} • SPA ≤ {spa_alpha:.3f} • DM ≤ {dm_alpha:.3f}</p>
        """
        if baseline_medians:
            deltas = _compute_deltas(med, baseline_medians)
            base_src = ""
            if baseline_meta:
                src = baseline_meta.get("source")
                if src == "file" and baseline_meta.get("path"):
                    base_src = f"file: {baseline_meta.get('path')}"
                elif src == "mlflow_run" and baseline_meta.get("run_id"):
                    base_src = f"mlflow run: {baseline_meta.get('run_id')}"
            html += f"""
        <h3>Comparison</h3>
        <p class="meta">Baseline — {base_src}</p>
        <table>
          <thead><tr><th>Metric</th><th>Current</th><th>Baseline</th><th>Delta</th></tr></thead>
          <tbody>
            <tr><td>DSR prob (↑)</td><td>{deltas['dsr_prob_median']['current']:.3f}</td><td>{deltas['dsr_prob_median']['baseline']:.3f}</td><td>{deltas['dsr_prob_median']['delta']:+.3f}</td></tr>
            <tr><td>SPA p (↓)</td><td>{deltas['spa_p_median']['current']:.3f}</td><td>{deltas['spa_p_median']['baseline']:.3f}</td><td>{deltas['spa_p_median']['delta']:+.3f}</td></tr>
            <tr><td>DM p (↓)</td><td>{deltas['dm_p_median']['current']:.3f}</td><td>{deltas['dm_p_median']['baseline']:.3f}</td><td>{deltas['dm_p_median']['delta']:+.3f}</td></tr>
          </tbody>
        </table>
            """
        # Optional visuals if per-fold returns are available
        if include_plots:
            try:
                from qedge.validation.plots import equity_curve_uri, drawdown_curve_uri, return_hist_uri

                # Read per-fold returns if present and stitch in chronological order
                series = []  # list of (i, ret)
                for part in sorted(p.glob("fold=*-returns.*")):
                    for rec in read_records_parquet_or_jsonl(part):
                        try:
                            series.append((int(rec.get("i", 0)), float(rec.get("ret", 0.0) or 0.0)))
                        except Exception:
                            continue
                series.sort(key=lambda t: t[0])
                returns = [v for _, v in series]
                if returns:
                    eq_uri = equity_curve_uri(returns)
                    dd_uri = drawdown_curve_uri(returns)
                    rh_uri = return_hist_uri(returns, bins=20)
                    html += f"""
        <h3>Visuals</h3>
        <div style="display:flex; gap: 12px; flex-wrap: wrap;">
          <div><img alt="equity" src="{eq_uri}" /></div>
          <div><img alt="drawdown" src="{dd_uri}" /></div>
          <div><img alt="hist" src="{rh_uri}" /></div>
        </div>
                    """
            except Exception:
                # Skip plots on any failure
                pass
        html += f"""
        <h3>Aggregate (median)</h3>
        <ul>
          <li>DSR probability: {dsr_med:.3f} {'✅' if (dsr_min is not None and dsr_med >= float(dsr_min)) else '❌'}</li>
          <li>SPA p-value: {spa_med:.3f} {'✅' if (spa_alpha is not None and spa_med <= float(spa_alpha)) else '❌'}</li>
          <li>DM p-value: {dm_med:.3f} {'✅' if (dm_alpha is not None and dm_med <= float(dm_alpha)) else '❌'}</li>
          <li>Pos rate: {pr_med:.3f}</li>
          <li>Neg rate: {nr_med:.3f}</li>
        </ul>
        <h3>Per-fold</h3>
        <table>
          <thead><tr><th>Fold</th><th>Train N</th><th>Test N</th><th>DSR prob</th><th>SPA p</th><th>DM p</th><th>+ rate</th><th>- rate</th></tr></thead>
          <tbody>
        """
        for r in rows:
            html += (
                f"<tr><td>{r.get('fold_id')}</td><td>{r.get('train_count')}</td><td>{r.get('test_count')}</td>"
                f"<td>{float(r.get('dsr_prob', 0.0)):.3f}</td>"
                f"<td>{float(r.get('spa_p', 1.0)):.3f}</td>"
                f"<td>{float(r.get('dm_p', 1.0)):.3f}</td>"
                f"<td>{float(r.get('pos_rate', 0.0)):.3f}</td>"
                f"<td>{float(r.get('neg_rate', 0.0)):.3f}</td></tr>"
            )
        html += "</tbody></table></body></html>"
    target = Path(out_dir) / "report.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    return str(target)


def write_json_report(
    out_dir: str | Path,
    *,
    edge_id: str | None = None,
    thresholds: Dict[str, float] | None = None,
    baseline_medians: Dict[str, float] | None = None,
    baseline_meta: Dict[str, Any] | None = None,
) -> str:
    p = Path(out_dir)
    rows = _read_fold_metrics(p)
    med = _aggregate_medians(rows) if rows else {
        "dsr_prob_median": 0.0,
        "spa_p_median": 1.0,
        "dm_p_median": 1.0,
        "pos_rate_median": 0.0,
        "neg_rate_median": 0.0,
    }
    passed, gate_info = _gate_decisions(med, thresholds)
    # Minimal, schema-versioned summary
    summary: Dict[str, Any] = {
        "schema_version": 1,
        "edge_id": edge_id,
        "generated_ts": datetime.now(timezone.utc).isoformat(),
        "folds": len(rows),
        "medians": med,
        "thresholds": gate_info.get("thresholds", {}),
        "decision": {"passed": passed, **({"reasons": gate_info.get("reasons")} if not passed and gate_info.get("reasons") else {})},
        "fold_metrics": rows,
    }
    if baseline_medians:
        summary["comparison"] = {
            "baseline": {
                **(baseline_meta or {}),
                "medians": baseline_medians,
            },
            "deltas": _compute_deltas(med, baseline_medians),
        }
    out_path = Path(out_dir) / "report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(out_path)


__all__ = [
    "write_html_report",
    "write_json_report",
    "_read_fold_metrics",
]
