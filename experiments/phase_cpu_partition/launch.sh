#!/usr/bin/env bash
set -euo pipefail

if (( $# < 4 )); then
    echo "Usage: $0 CPU phase-UNIT RUNTIME COMMAND [ARG ...]" >&2
    exit 2
fi

phase_cpu=$1
phase_unit=$2
phase_runtime=$3
shift 3

if [[ ! $phase_cpu =~ ^[0-7]$ || ! $phase_unit =~ ^phase-[a-z0-9-]+$ ]]; then
    echo "Choose a Phase CPU from 0 to 7 and a phase-* unit name." >&2
    exit 2
fi

exec systemd-run --user --collect --unit="$phase_unit" \
    --property="CPUAffinity=$phase_cpu" --property=AllowedCPUs=0-7 \
    --property="RuntimeMaxSec=$phase_runtime" --property=Nice=19 \
    --property=SystemCallFilter=~sched_setaffinity --property=SystemCallErrorNumber=EPERM \
    --setenv=OMP_NUM_THREADS=1 --setenv=OPENBLAS_NUM_THREADS=1 \
    --setenv=MKL_NUM_THREADS=1 --setenv=CUDA_VISIBLE_DEVICES= \
    "$@"
