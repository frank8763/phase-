"""Supervise one V2282 RPP or MPPI lane through the Phase isolation entry."""

import argparse
from datetime import datetime
import json
import os
import subprocess
from pathlib import Path

from readout import REGISTRY, ROOT, RUN, read, result_for

CPUS = {"RPP": 2, "MPPI": 3}
RUNNER = "experiments/v2281_strong_common_comparison/formal_native.py"


def checkpoint(lane, name, record):
    pending = lane / f".{name}.pending"
    pending.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    pending.replace(lane / name)


def start_ticks(pid):
    return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=CPUS)
    args = parser.parse_args()
    method = args.method
    cpu = CPUS[method]
    if os.sched_getaffinity(0) != {cpu}:
        raise RuntimeError(f"{method} requires Phase CPU{cpu}")
    cohort = read(RUN / "COHORT.json")
    task_ids = [task for task in cohort["tasks"] if task not in {"common_01", "common_09"}]
    tasks = {row["task"]["task_id"]: row["task"] for row in read(REGISTRY)["tasks"]}
    lane = RUN / method
    # Exclusive creation binds this permanently to one queue. The task
    # directory itself belongs to the original vehicle runner.
    lane.mkdir(exist_ok=False)
    status = {
        "method": method,
        "cpu": cpu,
        "formal_task": False,
        "task_ids": task_ids,
        "started_at": datetime.now().astimezone().isoformat(),
        "owner": {
            "pid": os.getpid(),
            "start_ticks": start_ticks(os.getpid()),
            "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        },
        "results": {},
    }
    for task_id in task_ids:
        output = lane / task_id
        status.update(state="RUNNING", active_task=task_id)
        command = [
            "timeout", "--kill-after=15", "900", str(ROOT / "run_phase.sh"),
            RUNNER, method, task_id, "--full-horizon", "--max-native",
            str(cohort["normal_native_cap"]), "--output-dir", str(output),
        ]
        with (lane / f"{task_id}.console").open("xb") as console:
            worker = subprocess.Popen(command, cwd=ROOT, stdout=console, stderr=subprocess.STDOUT)
            status["child"] = {"pid": worker.pid, "start_ticks": start_ticks(worker.pid)}
            checkpoint(lane, "LATEST.json", status)
            code = worker.wait()
        result = {"exit_code": code, "status": "RUNNER_EXITED"}
        if code == 0:
            try:
                result.update(result_for(method, tasks[task_id], cohort["normal_native_cap"],
                                         cohort["stop_native"]))
                result.pop("initial_packet", None)
            except (OSError, ValueError, KeyError, IndexError) as error:
                result.update(status="RECORD_CHECK_FAILED", error=str(error))
        failure_state = output / "vehicle/FAILED_NATIVE_STATE.npz"
        if failure_state.is_file():
            result.update(status="NATIVE_SAFETY_STOP",
                          failure_state=str(failure_state.relative_to(ROOT)))
        status["results"][task_id] = result
        status.update(active_task=None, child=None)
        if result["status"] != "COMPLETE_DIAGNOSTIC" or not result.get("task_bound"):
            status.update(state="STOPPED_AFTER_FAILURE", stopped_at_task=task_id)
            break
        checkpoint(lane, "LATEST.json", status)
    else:
        status["state"] = "QUEUE_COMPLETE"
    status["closed_at"] = datetime.now().astimezone().isoformat()
    checkpoint(lane, "LATEST.json", status)
    checkpoint(lane, "COMPLETION.json", status)
    return 0 if status["state"] == "QUEUE_COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
