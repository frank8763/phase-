#!/usr/bin/env bash
set -euo pipefail

phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_archive=experiments/v2292_narrow_development/publish.py
while systemctl --user is-active --quiet phase-v2291-open-development-guarded.service; do
    sleep 4
done
for phase_method in reference rpp mppi dwa rp-ccr; do
    test -s "runs/phase-v2291-open-turn-$phase_method-20261205-transport/REMOTE_CLOSURE.json"
done
test ! -f REVIEW_PENDING
if (( $(date +%s) + 900 > phase_cutoff )); then
    exit 0
fi
timeout 240 python3 -B "$phase_archive" source

for phase_task in north_of_vertical_partition east_of_horizontal_partition_short; do
    if (( $(date +%s) + 720 > phase_cutoff )); then
        exit 0
    fi
    phase_id="${phase_task//_/-}"
    phase_scope="runs/v2292_narrow_development/$phase_task/REFERENCE"
    phase_unit="phase-v2292-$phase_id"
    experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
        /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu" \
        /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" \
        experiments/v2292_narrow_development/run_reference.py "$phase_task"
    while systemctl --user is-active --quiet "$phase_unit.service"; do
        sleep 2
    done
    mkdir -p "$phase_scope"
    journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
    if [[ ! -s "$phase_scope/drive/RESULT.json" && ! -s "$phase_scope/drive/FAILURE.json" ]]; then
        printf '%s ended without a terminal record; evidence retained at %s\n' "$phase_task" "$phase_scope"
        exit 1
    fi
    timeout 360 python3 -B "$phase_archive" close "$phase_task"
done
