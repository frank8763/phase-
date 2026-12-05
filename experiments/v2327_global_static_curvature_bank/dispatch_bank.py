"""Freeze and dispatch the same static safety supervisor across four methods."""
from datetime import datetime, timedelta
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2327_global_static_curvature_bank"
PARENT = ROOT / "runs/v2323_global_static_pair"
PRIOR = ROOT / "runs/v2326_global_static_bound_allocator"
KEY = "west_east_full"
METHODS = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")
NAMES = ("RESULT.json", "FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
         "TRACE_AUDIT.json", "PAIR_AUDIT.json", "CAPABILITY_SUMMARY.json", "COMMON_GUARD_AUDIT.json", "CURVATURE_BANK_AUDIT.json")
spec = importlib.util.spec_from_file_location(
    "phase_v2323_dispatch", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
record = base.record


def read(path):
    return json.loads(path.read_text())


def run_service(method, stage, runtime):
    name = f"phase-v2327-{method.lower()}-{stage}"
    launch = ROOT / "experiments/phase_cpu_partition/launch.sh"
    env = [*base.service_environment()[:-1], str(HERE / "run_bank.py")]
    subprocess.run([str(launch), "2", name, f"{runtime}s", *env, stage, method], check=True)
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
    location = OUT if stage == "preflight" else OUT / KEY / method
    location.mkdir(parents=True, exist_ok=True)
    with (location / f"{stage}.console").open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", name, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True)


def freeze():
    ancestors = read(PRIOR / "SOURCE_READBACK.json")["files"]
    for name, sha in ancestors.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == sha, name
    files = [HERE / name for name in ("PROTOCOL.md", "run_bank.py", "dispatch_bank.py")]
    files += [OUT / name for name in ("TASKS.json", "PRIOR_REVIEW_GATE", "preflight.console", "BUILD.json", "PRODUCTION_MODEL_QUALIFICATION.json", "BANK_QUALIFICATION.json")]
    files += [PARENT / KEY / "PAIR_READBACK.json", PARENT / "PREFLIGHT.json",
              PRIOR / KEY / "RP-CCR-GUIDED/drive/RESULT.json"]
    with base.locks():
        record.sync(files, "Freeze a shared static braking supervisor and four full-course methods")
        proof = record.readback(files + [ROOT / name for name in ancestors])
        record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(method):
    scope = OUT / KEY / method
    terminal = scope / "drive"
    terminal.mkdir(parents=True, exist_ok=True)
    if not any((terminal / name).is_file() for name in NAMES[:2]):
        record.save(terminal / "FAILURE.json", record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD",
            "actual_native": None, "recorded_native": None, "formal_task": False,
        }))
    evidence = [terminal / name for name in NAMES if (terminal / name).is_file()]
    extra = [HERE / "PROTOCOL.md", OUT / "TASKS.json", OUT / "SOURCE_READBACK.json",
             PARENT / KEY / "PAIR_READBACK.json"]
    tag = f"phase-v2327-west-east-{method.lower()}-20261205"

    def scoped_api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = f"V2327 common curvature bank on the eight-meter static task, {method}."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync(evidence + extra, f"Record eight-meter guarded static {method}")
        record.transport.api = scoped_api
        try:
            record.archive(scope, tag, extra=extra + evidence)
        finally:
            record.transport.api = base.transport_api
    with (OUT / "CLOSED_ASSIGNMENTS").open("a") as stream:
        stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {method}\n")
    if (terminal / "FAILURE.json").is_file():
        raise RuntimeError(f"{method} physical or recording failure")
    if not (terminal / "CURVATURE_BANK_AUDIT.json").is_file():
        raise RuntimeError(f"{method} guard audit did not close")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    gate = ROOT / "REVIEW_PENDING"
    assert gate.read_text().startswith("V2326 global static allocator-bound comparison closed.")
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
    prior = read(PRIOR / KEY / "RP-CCR-GUIDED/drive/RESULT.json")
    assert prior["normal_native"] == 0
    assert prior["termination"] == "COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED"
    assert not list((PRIOR / KEY).glob("*/drive/FAILURE.json"))
    assert (OUT / "TASKS.json").read_bytes() == (PARENT / "TASKS.json").read_bytes()
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat() + "\n")
    with base.locks():
        gate.rename(OUT / "PRIOR_REVIEW_GATE")
    try:
        record.transport.api = base.transport_api
        run_service("RP-CCR-GUIDED", "preflight", 60)
        assert read(OUT / "PRODUCTION_MODEL_QUALIFICATION.json")["passed"] and read(OUT / "BANK_QUALIFICATION.json")["passed"]
        freeze()
        for method in METHODS:
            if datetime.now().astimezone() + timedelta(minutes=13) >= base.DEADLINE:
                return
            allocated = int(subprocess.check_output(["du", "-s", "--block-size=1", str(OUT)], text=True).split()[0])
            if allocated + 384 * 1024**2 > 2 * 1024**3:
                return
            run_service(method, "drive", 480)
            terminal = OUT / KEY / method / "drive"
            if (terminal / "RESULT.json").is_file():
                run_service(method, "audit", 90)
            close(method)
    finally:
        with gate.open("x") as stream:
            stream.write("V2327 global static curvature bank closed. Dynamic work awaits user review.\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
