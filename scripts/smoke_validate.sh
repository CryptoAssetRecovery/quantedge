#!/usr/bin/env bash
set -euo pipefail

export PYTHONPATH=${PYTHONPATH:-src}
export QEDGE_IO_PREFER_JSONL=1

EDGE_ID=${1:-e_smoke}

echo "[smoke] labeling to gold/${EDGE_ID}"
python -m qedge.cli label triple-barrier --edge-id "${EDGE_ID}" --golden-root tests/data/golden/bronze --pt-mult 1.0 --sl-mult 1.0 --max-hold 10 || true

echo "[smoke] running validation"
python -m qedge.cli validate run --edge-id "${EDGE_ID}" --folds 3 --purge 1 --embargo 1 || true

echo "[smoke] generating report"
python -m qedge.cli validate report --edge-id "${EDGE_ID}" || true

OUT_DIR="data_lake/gold/${EDGE_ID}/validation"
echo "[smoke] outputs in ${OUT_DIR}"
ls -la "${OUT_DIR}" || true

# Basic assertions
if ! ls "${OUT_DIR}"/fold=*.* >/dev/null 2>&1; then
  echo "[smoke] no fold outputs found" >&2
  exit 1
fi
if [ ! -f "${OUT_DIR}/report.html" ]; then
  echo "[smoke] report.html not found" >&2
  exit 1
fi
echo "[smoke] OK"
