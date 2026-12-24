#!/usr/bin/env bash
# Run with the active Python environment. Do not use Python -O.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
mode="${1:-stats}"
if [ "$#" -gt 0 ];then shift;fi
case "$mode" in
  stats)
    "$PY" -B -c "import sys; sys.exit(0 if __debug__ else 'Disable PYTHONOPTIMIZE.')"
    "$PY" -B recompute.py
    "$PY" -B report/verify.py
    "$PY" -B check_study.py --all
    "$PY" -B check_history.py
    "$PY" -B check_guard.py
    ;;
  build) "$PY" -B build.py ;;
  smoke)
    "$PY" -B build.py
    "$PY" -B simulate.py replay N N101_A_full
    "$PY" -B simulate.py solve N N101_A_full
    "$PY" -B simulate.py solve N N101_A_shooting
    ;;
  replay|solve) "$PY" -B simulate.py "$mode" "$@" ;;
  observations) "$PY" -B rebuild_observations.py "$@" ;;
  tables) "$PY" -B tables.py "$@" ;;
  batch) "$PY" -B batch.py "$@" ;;
  *) echo 'Expected stats | tables | build | smoke | replay | solve | observations | batch' >&2;exit 2 ;;
esac
