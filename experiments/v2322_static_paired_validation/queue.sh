#!/usr/bin/env bash
set -euo pipefail

phase_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)
cd "$phase_root"
test "$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)" = 5
phase_code=experiments/v2322_static_paired_validation
phase_out=runs/v2322_static_paired_validation
phase_cutoff=$(TZ=Asia/Shanghai date -d '2026-12-05 23:55' +%s)
phase_ros="$phase_root/runs/v856_nav2_foundation/rootfs"
phase_overlay="$phase_root/runs/v931_deadband_consistent_mppi/install"
phase_env=(/usr/bin/env
    "LD_LIBRARY_PATH=$phase_ros/opt/ros/jazzy/lib:$phase_ros/usr/lib/x86_64-linux-gnu:$phase_overlay/lib"
    "AMENT_PREFIX_PATH=$phase_overlay:$phase_ros/opt/ros/jazzy"
    RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOGGING_DISABLE_FILE_LOGGING=1
    "PHASE_HOST_NET_INODE=$(stat -Lc %i /proc/self/ns/net)"
    /usr/bin/aa-exec -p chatgpt -- "$phase_root/run_phase.sh" "$phase_code/run.py")
phase_methods=(REFERENCE RPP DWA MPPI RP-CCR)
test ! -e REVIEW_PENDING
test -f "$phase_overlay/lib/libphase_deadband_mppi.so"
test -d "$phase_ros/opt/ros/jazzy/share/ament_index/resource_index/packages"
flock -n runs/v1643_formal_parent_metadata/OWNER.lock flock -n runs/v648_static_unknown/execution.lock true

# noclobber keeps the once gate even if the system service is later collected.
(set -o noclobber; date -Is > "$phase_out/QUEUE.once")
set +e
trap 'phase_exit=$?; date -Is > "$phase_out/QUEUE_FINISHED"; printf "%s\n" "$phase_exit" > "$phase_out/QUEUE_EXIT"; exit "$phase_exit"' EXIT
set -e
for phase_method in "${phase_methods[@]}"; do
    phase_unit="phase-v2322-preflight-${phase_method,,}"
    systemd-run --user --wait --pipe --collect --unit="$phase_unit"         --property=CPUAffinity=2 --property=AllowedCPUs=0-7 --property=RuntimeMaxSec=45s         --property=Nice=19 --property=SystemCallFilter='~sched_setaffinity' --property=SystemCallErrorNumber=EPERM         "${phase_env[@]}" preflight east_passage_offset "$phase_method" \
        > "$phase_out/PREFLIGHT_$phase_method.console" 2>&1
    jq -Rc 'fromjson? | select(.passed == true and .physical_steps == 0)' \
        "$phase_out/PREFLIGHT_$phase_method.console" >> "$phase_out/PREFLIGHT.jsonl"
done
timeout 420 python3 -B "$phase_code/publish.py" source
for phase_task in east_passage_offset southwest_gentle_turn; do
    for phase_method in "${phase_methods[@]}"; do
        test ! -e REVIEW_PENDING
        if (( $(date +%s) + 840 > phase_cutoff )); then
            date -Is > "$phase_out/NO_FURTHER_STARTS"
            exit 0
        fi
        # Reserve room for the capped raw record and temporary upload assets.
        if (( $(du -s --block-size=1 "$phase_out" | cut -f1) + 384 * 1024 * 1024 > 2 * 1024 * 1024 * 1024 )); then
            date -Is > "$phase_out/STORAGE_STOP"
            exit 0
        fi
        if [[ "$phase_method" != REFERENCE && ! -s "$phase_out/$phase_task/PAIR_READBACK.json" ]]; then
            break
        fi
        phase_scope="$phase_out/$phase_task/$phase_method"
        phase_unit="phase-v2322-${phase_task//_/-}-${phase_method,,}"
        test ! -e "$phase_scope"
        experiments/phase_cpu_partition/launch.sh 2 "$phase_unit" 480s \
            "${phase_env[@]}" drive "$phase_task" "$phase_method"
        phase_pid=$(systemctl --user show "$phase_unit.service" -p MainPID --value)
        if [[ "$phase_pid" =~ ^[1-9][0-9]*$ && -r /proc/$phase_pid/stat ]]; then
            printf '%s %s %s %s\n' "$phase_unit" "$phase_pid" "$(awk '{print $22}' /proc/"$phase_pid"/stat)" \
                "$(cat /proc/sys/kernel/random/boot_id)" >> "$phase_out/OWNED_CHILD"
        fi
        while systemctl --user is-active --quiet "$phase_unit.service"; do sleep 2; done
        mkdir -p "$phase_scope/drive"
        journalctl --user -u "$phase_unit.service" --no-pager -o cat > "$phase_scope/SERVICE.console"
        if [[ ! -s "$phase_scope/drive/RESULT.json" && ! -s "$phase_scope/drive/FAILURE.json" ]]; then
            jq -n '{stage:"SERVICE_EXIT_WITHOUT_TERMINAL_RECORD",actual_native:null,recorded_native:null,formal_task:false}' \
                > "$phase_scope/drive/FAILURE.json"
        fi
        timeout 360 python3 -B "$phase_code/publish.py" close "$phase_task" "$phase_method"
        printf '%s %s %s\n' "$(date -Is)" "$phase_task" "$phase_method" >> "$phase_out/CLOSED_ASSIGNMENTS"
        if [[ -s "$phase_scope/drive/FAILURE.json" ]]; then
            exit 1
        fi
    done
done
