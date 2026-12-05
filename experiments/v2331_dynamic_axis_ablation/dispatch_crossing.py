"""Run dynamic axis ablation after the actual static queue has closed."""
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
OUT = ROOT / "runs/v2331_dynamic_axis_ablation"
STATIC = ROOT / "runs/v2330_static_terminal_alignment"
STATIC_DEADLINE = datetime.fromisoformat("2026-12-06T01:45:00+08:00")
KEY = "visible_crossing_B"
METHODS = ("AXIS-ABLATION", "RP-CCR-AXIS")
spec = importlib.util.spec_from_file_location("phase_static_archive",
    ROOT / "experiments/v2323_global_static_pair/dispatch.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
record = base.record


def read(path):
    return json.loads(path.read_text())


def await_static():
    while not (STATIC / "QUEUE_EXIT").is_file():
        if datetime.now().astimezone() > STATIC_DEADLINE + timedelta(minutes=2):
            return False
        if not static_active():
            return False
        time.sleep(15)
    return (STATIC / "QUEUE_EXIT").read_text().strip() == "0"


def static_active():
    processes = subprocess.check_output(["systemctl", "--user", "list-units", "--state=running",
                                         "phase-v2330*", "--no-legend"], text=True)
    return bool(processes.strip())


def verify_static():
    raw = STATIC / "west_east_aligned"
    have_pair, verified = False, []
    for task in ("west_east_aligned", "east_west_aligned"):
        for method in ("REFERENCE", "RP-CCR-GUIDED", "RPP", "DWA", "MPPI"):
            slug = f"phase-v2330-{task.replace('_', '-')}-{method.lower()}-20261206"
            archive = ROOT / "runs" / (slug+"-transport") / "REMOTE_CLOSURE.json"
            if not archive.is_file():
                continue
            p = read(archive)
            assert p["verified_members"] > 0 and p["verified_blocks"] > 0
            verified.append({"task": task, "method": method, "release": p["release"]})
    required = {(p["task"], p["method"]) for p in verified}
    assert all(("west_east_aligned", method) in required for method in ("REFERENCE", "RP-CCR-GUIDED"))
    assert len(required) == 10
    for method in ("REFERENCE", "RP-CCR-GUIDED"):
        path = raw / method / "drive"
        assert read(path / "RESULT.json")["development_pose_arrival"]
        assert read(path / "REPLAY.json")["passed"] and read(path / "INDEPENDENT_AUDIT.json")["passed"]
    record.save(OUT / "STATIC_READY.json", record.transport.encoded({
        "static_whole_course_and_candidate_arrival": True, "static_verified": verified,
    }))


def service(method, stage, wall):
    name = f"phase-v2331-{method.lower()}-{stage}"
    scope = OUT if stage == "preflight" else OUT / KEY / method
    env = [*base.service_environment()[:-1], str(HERE / "run_crossing.py")]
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
    old = read(ROOT / "runs/v2318_reacquire_entry/SOURCE_READBACK.json")
    for name, sha in old["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == sha, name
    paths = [HERE / name for name in ("PROTOCOL.md", "gates.py", "audit.py", "run_crossing.py", "dispatch_crossing.py")]
    paths += [OUT / name for name in ("STATIC_READY.json", "PREFLIGHT.json")]
    paths += [ROOT / name for name in ("experiments/v2320_range_quantized_crossing/screen.py",
                                       "runs/v2299_visible_crossing_reference/TASKS.json")]
    with base.locks():
        record.sync(paths, "Freeze the common dynamic range-lattice axis-memory ablation")
        proof = record.readback(paths)
        proof["inherited_actual_git"] = old["commit"]
        proof["files"] = {**old["files"], **proof["files"]}
        record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def verify_first_packet(path):
    reference = ROOT / "runs/v2299_visible_crossing_reference/visible_crossing_B/REFERENCE/drive/vehicle"
    own = path / "vehicle"
    def first(home):
        with gzip.open(home / "SENSORS.json.gz", "rt") as stream:
            return json.load(stream)[0]
    assert first(own) == first(reference)
    record.save(path / "FIRST_PACKET_PAIR.json", record.transport.encoded({
        "passed": True, "same_initial_frame": True, "online_actor_truth": False,
    }))


def close(method):
    scope = OUT / KEY / method
    terminal = scope / "drive"
    terminal.mkdir(parents=True, exist_ok=True)
    if not any((terminal / name).is_file() for name in base.NAMES[:2]):
        record.save(terminal / "FAILURE.json", record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "formal_task": False,
        }))
    if (terminal / "RESULT.json").is_file():
        verify_first_packet(terminal)
    names = (*base.NAMES, "TRAJECTORY_AUDIT.json", "FIRST_PACKET_PAIR.json")
    evidence = [terminal / name for name in names if (terminal / name).is_file()]
    extras = [HERE / "PROTOCOL.md", OUT / "SOURCE_READBACK.json", OUT / "PREFLIGHT.json"]
    tag = f"phase-v2331-visible-b-{method.lower()}-20261206"
    def scoped_api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = f"V2331 actual causal dynamic crossing B, {method}."
        return base.transport_api(route, value=value)
    with base.locks():
        record.sync(evidence + extras, f"Record dynamic crossing B {method}")
        record.transport.api = scoped_api
        try:
            record.archive(scope, tag, extra=evidence+extras)
        finally:
            record.transport.api = base.transport_api
    with (OUT / "CLOSED_ASSIGNMENTS").open("a") as stream:
        stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {method}\n")
    if (terminal / "FAILURE.json").is_file():
        raise RuntimeError(f"V2331 {method} evidence failure; counterpart held")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    if not await_static():
        return
    with (OUT / "STATIC_BARRIER_WAIT_END").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat()+"\n")
    verify_static()
    gate = ROOT / "REVIEW_PENDING"
    assert gate.read_text().startswith("V2330 overnight static queue closed.")
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat()+"\n")
    with base.locks():
        gate.rename(OUT / "PARTNER_GATE")
    try:
        record.transport.api = base.transport_api
        deadline = datetime.now().astimezone() + timedelta(minutes=45)
        service(METHODS[0], "preflight", 90)
        assert read(OUT / "PREFLIGHT.json")["passed"]
        freeze()
        for method in METHODS:
            if datetime.now().astimezone() + timedelta(minutes=15) >= deadline:
                return
            service(method, "drive", 720)
            close(method)
    finally:
        with gate.open("x") as stream:
            stream.write("V2331 dynamic mechanism queue closed; overnight follow-up continues.\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
