#!/usr/bin/env bash
set -euo pipefail

phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_code=experiments/v2304_narrow_rpp_entry_recovery
phase_out=runs/v2304_narrow_rpp_entry_recovery
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_overlay="$phase_root/runs/v931_deadband_consistent_mppi/install"
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
test ! -e REVIEW_PENDING
while systemctl --user is-active --quiet phase-v2303-narrow-four-continuation.service; do sleep 4; done
test ! -e "$phase_out/north_of_vertical_partition"
if (( $(date +%s) + 900 > phase_cutoff )); then exit 0; fi
timeout 180 python3 -B "$phase_code/publish.py" source

phase_unit=phase-v2304-rpp-narrow-north-recovery
experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
    /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu:$phase_overlay/lib" \
    AMENT_PREFIX_PATH="$phase_overlay:$phase_ros/opt/ros/jazzy" \
    RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOGGING_DISABLE_FILE_LOGGING=1 \
    /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" \
    "$phase_code/run.py" north_of_vertical_partition RPP
while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 2; done
phase_scope="$phase_out/north_of_vertical_partition/RPP"
mkdir -p "$phase_scope"
journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
test -s "$phase_scope/drive/RESULT.json" || test -s "$phase_scope/drive/FAILURE.json"
timeout 360 python3 -B "$phase_code/publish.py" close
