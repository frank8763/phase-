#!/usr/bin/env bash
set -euo pipefail
phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_out=runs/v2318_reacquire_entry
phase_code=experiments/v2318_reacquire_entry
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_scope="$phase_out/visible_crossing_B/REFERENCE"
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 22:45' +%s)
phase_unit=phase-v2318-causal-reacquire-crossing-b
test ! -e REVIEW_PENDING
test ! -e "$phase_scope"
test -s runs/phase-v2317-causal-reacquire-crossing-b-20261205-transport/REMOTE_CLOSURE.json
jq -e '.passed == true and .physical_steps == 0 and .isolated_import_check_passed == true' "$phase_out/PREFLIGHT.json" >/dev/null
if (( $(date +%s) + 1620 > phase_cutoff )); then exit 0; fi
timeout 120 python3 -B "$phase_code/publish.py" source
if (( $(date +%s) + 1500 > phase_cutoff )); then exit 0; fi
experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 1200s \
    /usr/bin/env LD_LIBRARY_PATH="$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu" \
    /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" "$phase_code/run.py"
while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 3; done
mkdir -p "$phase_scope/drive"
journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
if [[ ! -s "$phase_scope/drive/RESULT.json" && ! -s "$phase_scope/drive/FAILURE.json" ]]; then
    jq -n '{stage:"UNEXPECTED_SERVICE_EXIT",actual_native:null,recorded_native:null,formal_task:false}' > "$phase_scope/drive/FAILURE.json"
fi
timeout 300 python3 -B "$phase_code/publish.py" close
