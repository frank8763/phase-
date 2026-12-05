#!/usr/bin/env bash
set -euo pipefail

phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_code=experiments/v2303_narrow_four_methods
phase_out=runs/v2303_narrow_four_methods
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_overlay="$phase_root/runs/v931_deadband_consistent_mppi/install"
phase_anchor=phase-v2303-north-of-vertical-partition-dwa
test ! -e REVIEW_PENDING
test -s "runs/phase-v2303-north-of-vertical-partition-rpp-20261205-transport/REMOTE_CLOSURE.json"
test -d "$phase_ros/opt/ros/jazzy/share/ament_index/resource_index/packages"
test -d "$phase_overlay/lib"
test -f "$phase_overlay/lib/libphase_deadband_mppi.so"
while systemctl --user is-active --quiet "$phase_anchor.service"; do sleep 2; done
phase_anchor_scope="$phase_out/north_of_vertical_partition/DWA"
test -s "$phase_anchor_scope/drive/RESULT.json" || test -s "$phase_anchor_scope/drive/FAILURE.json"
journalctl --user -u "$phase_anchor.service" --no-pager -o cat > "$phase_anchor_scope/SERVICE.console"
timeout 360 python3 -B "$phase_code/publish.py" close north_of_vertical_partition DWA

flock -n runs/v1643_formal_parent_metadata/OWNER.lock flock -n runs/v648_static_unknown/execution.lock \
    timeout 150 python3 -B - <<'PY'
import importlib.util
from pathlib import Path

root = Path.cwd()
code = root / "experiments/v2303_narrow_four_methods"
out = root / "runs/v2303_narrow_four_methods"
spec = importlib.util.spec_from_file_location("frozen_publisher", code / "publish.py")
pub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pub)
receipt = out / "LAUNCHER_READBACK.json"
assert not receipt.exists()
source = [code / "CONTINUATION.md", code / "continue.sh"]
reference = root / "experiments/v2291_comparison_development/continue_queue.sh"
pub.record.sync(source + [reference], "Restore the verified ROS environment for the unused narrow runs")
proof = pub.record.readback(source + [reference])
pub.record.save(receipt, pub.record.transport.encoded(proof))
PY
declare -A phase_safety_hold
if [[ -s "$phase_anchor_scope/drive/FAILURE.json" ]] &&
    rg -q 'NATIVE_SAFETY_ANOMALY|NATIVE_CTRL_MUTATION|STATIC_GEOMETRY_MUTATION' "$phase_anchor_scope/drive/FAILURE.json"; then
    phase_safety_hold[DWA]=1
fi
for phase_task in north_of_vertical_partition east_of_horizontal_partition_short; do
    for phase_method in RPP DWA MPPI RP-CCR; do
        phase_slug="${phase_task//_/-}-${phase_method,,}"
        phase_scope="$phase_out/$phase_task/$phase_method"
        phase_unit="phase-v2303-$phase_slug"
        if [[ -s "runs/$phase_unit-20261205-transport/REMOTE_CLOSURE.json" ]]; then continue; fi
        [[ -z ${phase_safety_hold[$phase_method]+stopped} ]] || continue
        test ! -e "$phase_scope"
        test ! -e REVIEW_PENDING
        if (( $(date +%s) + 720 > phase_cutoff )); then exit 0; fi
        experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
            /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu:$phase_overlay/lib" \
            AMENT_PREFIX_PATH="$phase_overlay:$phase_ros/opt/ros/jazzy" \
            RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOGGING_DISABLE_FILE_LOGGING=1 \
            /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" \
            "$phase_code/run.py" "$phase_task" "$phase_method"
        while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 2; done
        mkdir -p "$phase_scope/drive"
        journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
        cp "$phase_out/LAUNCHER_READBACK.json" "$phase_scope/LAUNCH_BINDING.json"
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
