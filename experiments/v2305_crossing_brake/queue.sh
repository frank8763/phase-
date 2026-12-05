#!/usr/bin/env bash
set -euo pipefail
phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_out=runs/v2305_crossing_brake
phase_code=experiments/v2305_crossing_brake
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:00' +%s)
test ! -e REVIEW_PENDING
test ! -e "$phase_out/visible_crossing_A"
test ! -e "$phase_out/visible_crossing_B"
if (( $(date +%s) + 1080 > phase_cutoff )); then exit 0; fi
timeout 360 python3 -B "$phase_code/publish.py" source
for phase_case in visible_crossing_A visible_crossing_B; do
    if ! jq -e --arg c "$phase_case" '.cases[] | select(.task == $c) | .selected.geometry.passes == true' "$phase_out/SCREEN.json" >/dev/null; then
        continue
    fi
    test ! -e REVIEW_PENDING
    if (( $(date +%s) + 720 > phase_cutoff )); then exit 0; fi
    phase_slug="${phase_case,,}"
    phase_unit="phase-v2305-${phase_slug//_/-}-brake"
    phase_scope="$phase_out/$phase_case/BRAKE"
    test ! -e "$phase_scope"
    experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 360s \
        /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu" \
        /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" "$phase_code/branch.py" "$phase_case"
    while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 2; done
    mkdir -p "$phase_scope/drive"
    journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
    if [[ ! -s "$phase_scope/drive/RESULT.json" && ! -s "$phase_scope/drive/FAILURE.json" ]]; then
        jq -n '{stage:"UNEXPECTED_SERVICE_EXIT",actual_native:null,recorded_native:null,formal_task:false}' > "$phase_scope/drive/FAILURE.json"
    fi
    timeout 360 python3 -B "$phase_code/publish.py" close "$phase_case"
    test -s "$phase_scope/drive/RESULT.json"
done
