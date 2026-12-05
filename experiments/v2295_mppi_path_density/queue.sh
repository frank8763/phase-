#!/usr/bin/env bash
set -euo pipefail
phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_out="$phase_root/runs/v2295_mppi_path_density"
phase_code=experiments/v2295_mppi_path_density
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_overlay="$phase_root/runs/v931_deadband_consistent_mppi/install"
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
while systemctl --user is-active --quiet phase-v2294-curvature-queue.service; do sleep 4; done
for phase_method in dwa rp-ccr; do
    test -s "runs/phase-v2294-open-turn-$phase_method-20261205-transport/REMOTE_CLOSURE.json"
done
test ! -f REVIEW_PENDING
if (( $(date +%s) + 960 > phase_cutoff )); then exit 0; fi
timeout 240 python3 -B "$phase_code/publish.py" source
for phase_stage in frames drive; do
    phase_unit="phase-v2295-mppi-$phase_stage"
    experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
        /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu:$phase_overlay/lib" \
        AMENT_PREFIX_PATH="$phase_overlay:$phase_ros/opt/ros/jazzy" \
        RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOGGING_DISABLE_FILE_LOGGING=1 \
        /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" "$phase_code/run.py" "$phase_stage"
    while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 2; done
    journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_out/$phase_stage.console"
    if [[ $phase_stage == frames ]]; then
        test -s "$phase_out/FRAME_CHECK.json"
    else
        test -s "$phase_out/open_turn/MPPI/drive/RESULT.json" || test -s "$phase_out/open_turn/MPPI/drive/FAILURE.json"
        cp "$phase_out/$phase_stage.console" "$phase_out/open_turn/MPPI/SERVICE.console"
        timeout 360 python3 -B "$phase_code/publish.py" close
    fi
done
