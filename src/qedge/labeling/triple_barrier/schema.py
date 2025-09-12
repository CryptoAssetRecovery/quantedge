from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple

from qedge.utils.io import read_records_parquet_or_jsonl


def validate_labels_schema_pandera(path: str | Path) -> Tuple[bool, Dict[str, Any]]:
    """Strict schema validation using Pandera (optional).

    Returns (ok, summary). If Pandera/Pandas are unavailable, returns (False, reason).
    """
    try:
        import pandas as pd  # type: ignore
        import pandera as pa  # type: ignore
        from pandera.typing import Series  # type: ignore
    except Exception as e:
        return False, {"error": f"pandera_unavailable: {e}"}

    recs = read_records_parquet_or_jsonl(path)
    if not recs:
        return False, {"error": "no_records"}
    df = pd.DataFrame(recs)

    class LabelsModel(pa.DataFrameModel):  # type: ignore
        symbol: Series[str]
        timeframe: Series[str]
        ts_utc: Series[object]
        label: Series[int]
        pt_price: Series[float]
        sl_price: Series[float]
        exit_ts_utc: Series[object]
        outcome: Series[str]

        class Config:
            strict = True

    try:
        _ = LabelsModel.validate(df, lazy=True)
        # Outcome domain check
        allowed = {"pt", "sl", "timeout"}
        oset = set(str(x) for x in df["outcome"].unique())
        if not oset.issubset(allowed):
            bad = sorted(list(oset - allowed))
            return False, {"error": "bad_outcomes", "values": bad}
        # Label domain check
        if not set(int(x) for x in set(df["label"].unique())).issubset({-1, 0, 1}):
            return False, {"error": "bad_labels"}
        return True, {"count": int(len(df))}
    except Exception as e:
        return False, {"error": str(e)}

