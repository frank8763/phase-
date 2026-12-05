#!/usr/bin/env bash
set -euo pipefail
phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_out="$phase_root/runs/v2296_rpccr_pose_goal"
phase_code=experiments/v2296_rpccr_pose_goal
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
while systemctl --user is-active --quiet phase-v2295-mppi-density-queue.service; do sleep 4; done
test -s runs/phase-v2295-mppi-open-turn-20261205-transport/REMOTE_CLOSURE.json
test ! -f REVIEW_PENDING
if (( $(date +%s) + 960 > phase_cutoff )); then exit 0; fi
timeout 240 python3 -B "$phase_code/publish.py" source
phase_unit=phase-v2296-rpccr-pose-goal
experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
    /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu" \
    /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" "$phase_code/run.py"
while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 2; done
phase_scope="$phase_out/open_turn/RP-CCR"
mkdir -p "$phase_scope"
journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
test -s "$phase_scope/drive/RESULT.json" || test -s "$phase_scope/drive/FAILURE.json"
timeout 360 python3 -B "$phase_code/publish.py" close
