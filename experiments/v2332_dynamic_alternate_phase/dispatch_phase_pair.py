"""Complete the untouched physical phase after the original dynamic ablation."""
from datetime import datetime, timedelta
import gzip
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2332_dynamic_alternate_phase"
KEY = "visible_crossing_B"
METHODS = ("REFERENCE", "AXIS-ABLATION", "RP-CCR-AXIS")
PRIOR = ROOT / "runs/v2335_dynamic_axis_audit_recovery"
spec = importlib.util.spec_from_file_location("phase_static_archive",
    ROOT / "experiments/v2323_global_static_pair/dispatch.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
record = base.record


def read(path):
    return json.loads(path.read_text())


def wait_prior():
    while not (PRIOR / "QUEUE_EXIT").is_file():
        units = subprocess.check_output(["systemctl", "--user", "list-units", "--state=running",
                                        "phase-v2335*", "--no-legend"], text=True)
        if not units.strip():
            return False
        time.sleep(15)
    verified = ROOT / "runs/phase-v2335-visible-b-rp-ccr-axis-20261206-transport/REMOTE_CLOSURE.json"
    return ((PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
            and verified.is_file() and read(verified)["verified_members"] > 0
            and read(PRIOR / "AXIS-ABLATION_RECOVERED_OUTCOME.json")["passed"])


def service(method, stage, wall):
    name = f"phase-v2332-{method.lower()}-{stage}"
    scope = OUT if stage == "preflight" else OUT / KEY / method
    env = [*base.service_environment()[:-1], str(HERE / "run_phase_pair.py")]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", name, f"{wall}s",
                    *env, stage, method], check=True)
    systemctl = ["systemctl", "--user"]
    pid = subprocess.check_output(systemctl + ["show", name, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        start = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{name} {pid} {start} {boot}\n")
    while subprocess.run(systemctl + ["is-active", "--quiet", name]).returncode == 0:
        time.sleep(2)
    scope.mkdir(parents=True, exist_ok=True)
    with (scope / (stage+".console")).open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", name, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True)


def freeze():
    old = read(PRIOR / "SOURCE_READBACK.json")
    for name, sha in old["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == sha, name
    paths = [HERE / name for name in ("PROTOCOL.md", "run_phase_pair.py", "dispatch_phase_pair.py", "audit.py")]
    paths += [OUT / "TASKS.json", OUT / "WAIT_BEFORE_RECOVERY_EXIT",
              ROOT / "experiments/v2299_visible_crossing_reference/run.py"]
    with base.locks():
        record.sync(paths, "Freeze the untouched physical phase in the matched dynamic ablation")
        proof = record.readback(paths)
        proof["inherited_actual_git"] = old["commit"]
        proof["files"] = {**old["files"], **proof["files"]}
        record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def first_packet(path):
    with gzip.open(path / "vehicle/SENSORS.json.gz", "rt") as stream:
        return json.load(stream)[0]


def close(method):
    scope = OUT / KEY / method
    terminal = scope / "drive"
    terminal.mkdir(parents=True, exist_ok=True)
    if not any((terminal / name).is_file() for name in base.NAMES[:2]):
        record.save(terminal / "FAILURE.json", record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "formal_task": False,
        }))
    if method != "REFERENCE" and (terminal / "RESULT.json").is_file():
        same = first_packet(terminal) == first_packet(OUT / KEY / "REFERENCE/drive")
        assert same
        record.save(terminal / "FIRST_PACKET_PAIR.json", record.transport.encoded({
            "passed": same, "same_initial_frame": True, "online_actor_truth": False,
        }))
    names = (*base.NAMES, "TRAJECTORY_AUDIT.json", "FIRST_PACKET_PAIR.json", "TRACE_AUDIT.json",
             "ACTOR_AUDIT.json")
    evidence = [terminal / name for name in names if (terminal / name).is_file()]
    extras = [HERE / "PROTOCOL.md", OUT / "SOURCE_READBACK.json", OUT / "TASKS.json"]
    if method != "REFERENCE":
        extras.append(OUT / "PREFLIGHT.json")
    tag = f"phase-v2332-visible-b-alt-{method.lower()}-20261206"
    def scoped_api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = f"V2332 untouched physical phase of dynamic crossing B, {method}."
        return base.transport_api(route, value=value)
    with base.locks():
        record.sync(evidence + extras, f"Record alternate dynamic crossing B {method}")
        record.transport.api = scoped_api
        try:
            record.archive(scope, tag, extra=evidence+extras)
        finally:
            record.transport.api = base.transport_api
    with (OUT / "CLOSED_ASSIGNMENTS").open("a") as stream:
        stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {method}\n")
    if (terminal / "FAILURE.json").is_file():
        raise RuntimeError(f"V2332 {method} evidence failure")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    if not wait_prior():
        return
    gate = ROOT / "REVIEW_PENDING"
    assert gate.read_text().startswith("V2335 dynamic axis recovery queue closed")
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat()+"\n")
    with base.locks():
        gate.rename(OUT / "PRIOR_REVIEW_GATE")
    try:
        record.transport.api = base.transport_api
        deadline = datetime.now().astimezone() + timedelta(minutes=55)
        freeze()
        service("REFERENCE", "drive", 720)
        close("REFERENCE")
        reference = OUT / KEY / "REFERENCE/drive"
        if not read(reference / "RESULT.json")["development_pose_arrival"]:
            return
        assert read(reference / "REPLAY.json")["passed"] and read(reference / "INDEPENDENT_AUDIT.json")["passed"]
        assert read(reference / "ACTOR_AUDIT.json")["passed"]
        service("REFERENCE", "preflight", 120)
        if not read(OUT / "PREFLIGHT.json")["passed"]:
            return
        paths = [OUT / "PREFLIGHT.json", reference / "RESULT.json", reference / "ACTOR_AUDIT.json"]
        with base.locks():
            record.sync(paths, "Freeze actual alternate-phase initial sensor qualification")
            proof = record.readback(paths)
            record.save(OUT / "PAIR_READBACK.json", record.transport.encoded(proof))
        for method in METHODS[1:]:
            if datetime.now().astimezone() + timedelta(minutes=15) >= deadline:
                return
            service(method, "drive", 720)
            close(method)
    finally:
        with gate.open("x") as stream:
            stream.write("V2332 alternate dynamic phase closed; overnight follow-up continues.\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
