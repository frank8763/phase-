"""Read back a distinct static recovery freeze and execute its sole attempt."""
from datetime import datetime, timedelta
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2329_global_static_stop_retry"
PARENT = ROOT / "runs/v2328_global_static_entry_clearance"
KEY, METHOD = "west_east_full", "RP-CCR-RECOVER"
spec = importlib.util.spec_from_file_location("transport_scope",
    ROOT / "experiments/v2323_global_static_pair/dispatch.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
record = base.record
TAG = "phase-v2329-west-east-recover-20261205"


def read(path):
    return json.loads(path.read_text())


def service(stage, runtime):
    unit = "phase-v2329-static-" + stage
    command = [
        str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", unit, f"{runtime}s",
        *base.service_environment()[:-1], str(HERE / "run_retry.py"), stage,
    ]
    subprocess.run(command, check=True)
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    with (OUT / (stage + ".console")).open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True)


def freeze():
    inherited = read(PARENT / "SOURCE_READBACK.json")
    for name, digest in inherited["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    paths = [HERE / name for name in ("PROTOCOL.md", "run_retry.py", "dispatch_retry.py")]
    paths += [OUT / name for name in ("TASKS.json", "BUILD.json", "RECOVERY_QUALIFICATION.json", "preflight.console")]
    paths += [PARENT / "SOURCE_READBACK.json", PARENT / KEY / "PAIR_READBACK.json",
              PARENT / KEY / "RP-CCR-GUIDED/drive/RESULT.json"]
    with base.locks():
        record.sync(paths, "Freeze a single retained-stop static terminal recovery")
        proof = record.readback(paths)
        proof["inherited_remote_commit"] = inherited["commit"]
        proof["files"] = {**inherited["files"], **proof["files"]}
        record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close():
    scope = OUT / KEY / METHOD
    terminal = scope / "drive"
    terminal.mkdir(parents=True, exist_ok=True)
    if not any((terminal / name).is_file() for name in ("RESULT.json", "FAILURE.json")):
        record.save(terminal / "FAILURE.json", record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "formal_task": False,
        }))
    (scope / "SERVICE.console").write_text((OUT / "drive.console").read_text() + (
        (OUT / "audit.console").read_text() if (OUT / "audit.console").is_file() else ""))
    names = (*base.NAMES, "COMMON_GUARD_AUDIT.json", "TERMINAL_RETRY_AUDIT.json")
    evidence = [terminal / name for name in names if (terminal / name).is_file()]
    extras = [HERE / "PROTOCOL.md", OUT / "SOURCE_READBACK.json", OUT / "RECOVERY_QUALIFICATION.json"]

    def scoped_api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "V2329 static full-course optional terminal recovery after a reserved brake."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync(evidence + extras, "Record the complete static terminal recovery attempt")
        record.transport.api = scoped_api
        try:
            record.archive(scope, TAG, extra=evidence + extras)
        finally:
            record.transport.api = base.transport_api


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    gate = ROOT / "REVIEW_PENDING"
    assert gate.read_text().startswith("V2328 static entry-clearance comparison closed.")
    assert (PARENT / "QUEUE_EXIT").is_file()
    assert (ROOT / "runs/phase-v2328-west-east-rp-ccr-guided-20261205-transport/REMOTE_CLOSURE.json").is_file()
    assert read(PARENT / KEY / "RP-CCR-GUIDED/drive/CURVATURE_BANK_AUDIT.json")["passed"]
    assert read(PARENT / KEY / "RP-CCR-GUIDED/drive/RESULT.json")["normal_native"] == 9480
    if datetime.now().astimezone() + timedelta(minutes=2) >= base.DEADLINE:
        return
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat() + "\n")
    with base.locks():
        gate.rename(OUT / "PRIOR_REVIEW_GATE")
    try:
        record.transport.api = base.transport_api
        service("preflight", 45)
        freeze()
        if not read(OUT / "RECOVERY_QUALIFICATION.json")["passed"]:
            return
        if datetime.now().astimezone() + timedelta(minutes=10) >= base.DEADLINE:
            return
        service("drive", 390)
        if (OUT / KEY / METHOD / "drive/RESULT.json").is_file():
            service("audit", 75)
        close()
    finally:
        with gate.open("x") as stream:
            stream.write("V2329 static recovery closed. Dynamic work awaits user review.\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
