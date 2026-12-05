#!/usr/bin/env bash
set -euo pipefail

phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
phase_out=runs/v2299_visible_crossing_reference
phase_code=experiments/v2299_visible_crossing_reference
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
test ! -e REVIEW_PENDING
test ! -e "$phase_out/visible_crossing_A"
test ! -e "$phase_out/visible_crossing_B"
test -s runs/phase-v2296-rpccr-pose-goal-20261205-transport/REMOTE_CLOSURE.json
if (( $(date +%s) + 1020 > phase_cutoff )); then exit 0; fi
timeout 300 python3 -B "$phase_code/publish.py" source

for phase_task in visible_crossing_A visible_crossing_B; do
    if (( $(date +%s) + 720 > phase_cutoff )); then exit 0; fi
    test ! -e REVIEW_PENDING
    phase_unit="phase-v2299-${phase_task,,}"
    phase_unit="${phase_unit//_/-}"
    phase_scope="$phase_out/$phase_task/REFERENCE"
    test ! -e "$phase_scope"
    experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
        /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu" \
        /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" "$phase_code/run.py" "$phase_task"
    while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 2; done
    mkdir -p "$phase_scope/drive"
    journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
    if [[ ! -s "$phase_scope/drive/RESULT.json" && ! -s "$phase_scope/drive/FAILURE.json" ]]; then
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
    timeout 360 python3 -B "$phase_code/publish.py" close "$phase_task"
done
