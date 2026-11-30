#!/usr/bin/env bash
# Regenerate every Project Ananke proposal deliverable from source.
set -euo pipefail
cd "$(dirname "$0")"

echo "[1/4] feasibility study (simulator)"
( cd feasibility && python3 sbr_feasibility.py )

echo "[2/4] result figures"
( cd feasibility && python3 make_figures.py )

echo "[3/4] architecture diagrams"
( cd scripts && python3 make_diagrams.py )

echo "[4/4] PDF"
python3 scripts/build_pdf.py

echo
echo "Done -> docs/ChaosAI_Research_Proposal.pdf"
