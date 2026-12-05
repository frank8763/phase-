#!/usr/bin/env bash
# Sequence the two registered open tasks with one vehicle service at a time.
set -euo pipefail

phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_overlay="$phase_root/runs/v931_deadband_consistent_mppi/install"
phase_runs="$phase_root/runs/v2291_comparison_development"
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
phase_archive=experiments/v2291_comparison_development/publish.py
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5

for phase_task in open_straight open_turn; do
    for phase_method in REFERENCE RPP MPPI DWA RP-CCR; do
        phase_tag="phase-v2291-${phase_task//_/-}-${phase_method,,}-20261205"
        phase_scope="$phase_runs/$phase_task/$phase_method"
        if [[ -f "runs/$phase_tag-transport/REMOTE_CLOSURE.json" ]]; then
            continue
        fi
        if [[ $phase_method != REFERENCE ]]; then
            if ! jq -e '.development_pose_arrival' "$phase_runs/$phase_task/REFERENCE/drive/RESULT.json" >/dev/null; then
                printf '%s %s held by reference outcome\n' "$phase_task" "$phase_method"
                continue
            fi
        fi
        if (( $(date +%s) + 720 > phase_cutoff )); then
            printf '%s %s held by existing 22:00 deadline\n' "$phase_task" "$phase_method"
            exit 0
        fi
        phase_unit="phase-v2291-${phase_task//_/-}-${phase_method,,}"
        if [[ ! -d "$phase_scope/drive" ]]; then
            experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
                /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu:$phase_overlay/lib" \
                AMENT_PREFIX_PATH="$phase_overlay:$phase_ros/opt/ros/jazzy" \
                RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOGGING_DISABLE_FILE_LOGGING=1 \
                /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" \
                experiments/v2291_comparison_development/drive.py "$phase_task" "$phase_method"
        fi
        while systemctl --user is-active --quiet "$phase_unit.service"; do
            sleep 2
        done
        mkdir -p "$phase_scope"
        if [[ ! -f "$phase_scope/SERVICE.console" ]]; then
            journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
        fi
        if [[ ! -s "$phase_scope/drive/RESULT.json" && ! -s "$phase_scope/drive/FAILURE.json" ]]; then
            printf '%s %s ended without a terminal record; evidence retained at %s\n' \
                "$phase_task" "$phase_method" "$phase_scope"
            exit 1
        fi
        timeout 360 python3 -B "$phase_archive" close "$phase_task" "$phase_method"
    done
done
