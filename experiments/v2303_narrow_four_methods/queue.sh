#!/usr/bin/env bash
set -euo pipefail

phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
phase_out=runs/v2303_narrow_four_methods
phase_code=experiments/v2303_narrow_four_methods
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
declare -A phase_safety_hold
test ! -e REVIEW_PENDING
if (( $(date +%s) + 1080 > phase_cutoff )); then exit 0; fi
timeout 360 python3 -B "$phase_code/publish.py" source
for phase_task in north_of_vertical_partition east_of_horizontal_partition_short; do
    for phase_method in RPP DWA MPPI RP-CCR; do
        [[ -z ${phase_safety_hold[$phase_method]+stopped} ]] || continue
        test ! -e REVIEW_PENDING
        if (( $(date +%s) + 720 > phase_cutoff )); then exit 0; fi
        phase_scope="$phase_out/$phase_task/$phase_method"
        test ! -e "$phase_scope"
        phase_unit="phase-v2303-${phase_task//_/-}-${phase_method,,}"
        experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
            /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu" \
            /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" \
            "$phase_code/run.py" "$phase_task" "$phase_method"
        while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 2; done
        mkdir -p "$phase_scope/drive"
        journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
        phase_missing=0
        if [[ ! -s "$phase_scope/drive/RESULT.json" && ! -s "$phase_scope/drive/FAILURE.json" ]]; then
            phase_missing=1
            python3 -B - "$phase_scope/drive" <<'PY'
import json
from pathlib import Path
import sys

drive = Path(sys.argv[1])
progress = drive / "PROGRESS.json"
last = json.loads(progress.read_text())["native"] if progress.is_file() else None
failure = {"stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "formal_task": False,
           "actual_native": None, "recorded_native": None, "last_reported_native": last}
(drive / "FAILURE.json").write_text(json.dumps(failure, indent=2) + "\n")
PY
        fi
        timeout 360 python3 -B "$phase_code/publish.py" close "$phase_task" "$phase_method"
        if (( phase_missing )); then exit 1; fi
        if [[ -s "$phase_scope/drive/FAILURE.json" ]] &&
            rg -q 'NATIVE_SAFETY_ANOMALY|NATIVE_CTRL_MUTATION|STATIC_GEOMETRY_MUTATION' "$phase_scope/drive/FAILURE.json"; then
            phase_safety_hold[$phase_method]=1
        fi
    done
done
