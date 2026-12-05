"""Freeze and run the one bounded global renewal experiment."""
from datetime import datetime, timedelta
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2324_global_static_renewal"
PARENT = ROOT / "runs/v2323_global_static_pair"
KEY, METHOD = "west_east_full", "RP-CCR-RENEWAL"
TAG = "phase-v2324-west-east-full-renewal-20261205"
spec = importlib.util.spec_from_file_location(
    "phase_v2323_dispatch", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
record = base.record


def read(path):
    return json.loads(path.read_text())


def service_command():
    return [*base.service_environment()[:-1], str(HERE / "run_renewal.py")]


def stopped_unit(name, args, maxsec):
    launch = ROOT / "experiments/phase_cpu_partition/launch.sh"
    subprocess.run([str(launch), "2", name, f"{maxsec}s", *service_command(), args], check=True)
    systemctl = ["systemctl", "--user"]
    pid = subprocess.run(systemctl + ["show", name, "-p", "MainPID", "--value"],
                         capture_output=True, text=True).stdout.strip()
    path = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and path.is_file():
        start = path.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{name} {pid} {start} {boot}\n")
    while subprocess.run(systemctl + ["is-active", "--quiet", name]).returncode == 0:
        time.sleep(2)
    with (OUT / f"{args}.console").open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", name, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True)


def freeze():
    inherited = read(PARENT / "SOURCE_READBACK.json")["files"]
    for name, sha in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == sha, name
    files = [HERE / file for file in ("PROTOCOL.md", "run_renewal.py", "dispatch_renewal.py", "audit_dwa_stop.py")]
    files += [OUT / name for name in ("TASKS.json", "PRIOR_REVIEW_GATE", "preflight.console", "DWA_SAFETY_STOP_REPLAY.json")]
    files += [PARENT / KEY / "PAIR_READBACK.json"]
    with base.locks():
        record.sync(files, "Freeze measured-state renewal of the original Phase static planner")
        proof = record.readback(files + [ROOT / name for name in inherited])
        record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close():
    scope = OUT / KEY / METHOD
    terminal = scope / "drive"
    terminal.mkdir(parents=True, exist_ok=True)
    diagnostics = scope / "SERVICE.console"
    diagnostics.write_text((OUT / "drive.console").read_text() + (
        (OUT / "audit.console").read_text() if (OUT / "audit.console").is_file() else ""))
    if not any((terminal / name).is_file() for name in base.NAMES[:2]):
        record.save(terminal / "FAILURE.json", record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "actual_native": None,
            "recorded_native": None, "formal_task": False,
        }))
    names = [*base.NAMES, "RENEWAL_INDEPENDENT_AUDIT.json"]
    evidence = [terminal / name for name in names if (terminal / name).is_file()]
    extra = [HERE / "PROTOCOL.md", OUT / "TASKS.json", OUT / "SOURCE_READBACK.json"]
    extra += [PARENT / KEY / "PAIR_READBACK.json"]
    def scoped_api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "V2324 measured-state renewal on the original eight-meter static task."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync(evidence + extra, "Record the global Phase static renewal outcome")
        record.transport.api = scoped_api
        try:
            record.archive(scope, TAG, extra=extra + evidence)
        finally:
            record.transport.api = base.transport_api


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    gate = ROOT / "REVIEW_PENDING"
    assert (PARENT / "QUEUE_EXIT").read_text().strip() == "1"
    assert (ROOT / "runs/phase-v2323-west-east-full-dwa-20261205-transport/REMOTE_CLOSURE.json").is_file()
    assert not (PARENT / KEY / "MPPI").exists()
    assert gate.read_text().startswith("V2323 global static queue closed.")
    assert datetime.now().astimezone() + timedelta(minutes=24) < base.DEADLINE
    assert (OUT / "TASKS.json").read_bytes() == (PARENT / "TASKS.json").read_bytes()
    for method in ("REFERENCE", "RP-CCR", "RP-CCR-MARGIN"):
        assert (ROOT / "runs" / f"phase-v2323-west-east-full-{method.lower()}-20261205-transport/REMOTE_CLOSURE.json").is_file()
    first = read(PARENT / KEY / "RP-CCR/drive/RESULT.json")
    assert not first["development_pose_arrival"] and first["normal_native"] == 4400
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat() + "\n")
    with base.locks():
        gate.rename(OUT / "PRIOR_REVIEW_GATE")
    try:
        record.transport.api = base.transport_api
        audit_dwa = [*base.service_environment()[:-1], str(HERE / "audit_dwa_stop.py")]
        subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"),
                        "2", "phase-v2324-dwa-stop-audit", "180s", *audit_dwa], check=True)
        while subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                              "phase-v2324-dwa-stop-audit"]).returncode == 0:
            time.sleep(2)
        assert read(OUT / "DWA_SAFETY_STOP_REPLAY.json")["passed"]
        stopped_unit("phase-v2324-renewal-preflight", "preflight", 60)
        assert '"passed": true' in (OUT / "preflight.console").read_text()
        freeze()
        assert datetime.now().astimezone() + timedelta(minutes=20) < base.DEADLINE
        stopped_unit("phase-v2324-west-east-renewal", "drive", 780)
        if (OUT / KEY / METHOD / "drive/RESULT.json").exists():
            stopped_unit("phase-v2324-west-east-renewal-audit", "audit", 120)
        close()
    finally:
        with gate.open("x") as stream:
            stream.write("V2324 static renewal closed. Dynamic work awaits user review.\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
