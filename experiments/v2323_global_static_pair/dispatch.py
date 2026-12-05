"""Dispatch the bounded, single-CPU West–East static queue and verify each archive."""
from contextlib import contextmanager
from datetime import datetime, timedelta
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2323_global_static_pair"
KEY = "west_east_full"
METHODS = ("REFERENCE", "RP-CCR", "RP-CCR-MARGIN", "RPP", "DWA", "MPPI")
DEADLINE = datetime.fromisoformat("2026-12-05T23:55:00+08:00")
NAMES = ("RESULT.json", "FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
         "TRACE_AUDIT.json", "PAIR_AUDIT.json", "CAPABILITY_SUMMARY.json")
spec = importlib.util.spec_from_file_location(
    "phase_transport", ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
api = record.transport.api


def read(path):
    return json.loads(path.read_text())


def transport_api(route, *, value=None):
    for attempt in range(3):
        try:
            return api(route, value=value)
        except RuntimeError as error:
            transient = ("EOF", "connection reset", "connection timed out", "TLS handshake timeout",
                         "HTTP 502", "HTTP 503", "HTTP 504")
            if value is not None or attempt == 2 or not any(word in str(error) for word in transient):
                raise
            print(f"Retrying read {route}", flush=True)
            time.sleep(2 * (attempt + 1))


@contextmanager
def locks():
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def service_environment():
    rootfs = ROOT / "runs/v856_nav2_foundation/rootfs"
    ros = rootfs / "opt/ros/jazzy"
    overlay = ROOT / "runs/v931_deadband_consistent_mppi/install"
    return [
        "/usr/bin/env", f"LD_LIBRARY_PATH={ros / 'lib'}:{rootfs / 'usr/lib/x86_64-linux-gnu'}:{overlay / 'lib'}",
        f"AMENT_PREFIX_PATH={overlay}:{ros}", "RMW_IMPLEMENTATION=rmw_fastrtps_cpp",
        "ROS_LOGGING_DISABLE_FILE_LOGGING=1", "OMP_NUM_THREADS=1", "OPENBLAS_NUM_THREADS=1",
        "MKL_NUM_THREADS=1", "CUDA_VISIBLE_DEVICES=",
        f"PHASE_HOST_NET_INODE={Path('/proc/self/ns/net').stat().st_ino}",
        "/usr/bin/aa-exec", "-p", "chatgpt", "--", str(ROOT / "run_phase.sh"), str(HERE / "run.py"),
    ]


def qualify():
    proof = []
    for method in METHODS:
        command = [
            "systemd-run", "--user", "--wait", "--pipe", "--collect", "--unit=phase-v2323-preflight-"+method.lower(),
            "--property=CPUAffinity=2", "--property=AllowedCPUs=0-7", "--property=RuntimeMaxSec=45s",
            "--property=Nice=19", "--property=SystemCallFilter=~sched_setaffinity", "--property=SystemCallErrorNumber=EPERM",
            *service_environment(), "preflight", method,
        ]
        proc = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
        (OUT / f"PREFLIGHT_{method}.console").write_text(proc.stdout)
        if proc.returncode:
            proof.append({"method": method, "passed": False, "physical_steps": 0,
                          "service_return_code": proc.returncode})
            continue
        observations = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith('{"passed":')]
        assert len(observations) == 1 and observations[0]["method"] == method
        assert observations[0]["passed"] and observations[0]["isolated_network"] and observations[0]["physical_steps"] == 0
        proof += observations
    record.save(OUT / "PREFLIGHT.json", record.transport.encoded(proof))
    return {row["method"] for row in proof if row["passed"]}


def freeze():
    parents = read(ROOT / "runs/v2322_static_paired_validation/SOURCE_READBACK.json")["files"]
    for name, digest in parents.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    files = [HERE / name for name in (
        "PROTOCOL.md", "dispatch.py", "run.py", "prepare.py", "rpccr_margin.py", "rpccr_search_v1.cpp")]
    files += [OUT / name for name in (
        "TASKS.json", "GEOMETRY.json", "TASKS_INITIAL_SCREEN.json", "GEOMETRY_INITIAL_SCREEN.json",
        "MARGIN_BUILD.json", "PREFLIGHT.json", "PRIOR_REVIEW_GATE", "PREQUEUE_IMPORT_ERROR.console")]
    files.extend(sorted((OUT / "prephysical_attempt").iterdir()))
    files += [OUT / "PREPHYSICAL_REVIEW_GATE"]
    files.extend(OUT.glob("PREFLIGHT_*.console"))
    files.append(ROOT / read(OUT / "MARGIN_BUILD.json")["binary_path"])
    with locks():
        record.sync(files, "Freeze the eight-meter static paired trial and RP-CCR yaw margin")
        proof = record.readback(files + [ROOT / name for name in parents])
        record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(method):
    scope = OUT / KEY / method
    terminal = scope / "drive"
    selected = [terminal / name for name in NAMES if (terminal / name).is_file()]
    assert any(path.name in NAMES[:2] for path in selected)
    source = OUT / "SOURCE_READBACK.json"
    pair = OUT / KEY / "PAIR_READBACK.json"
    extra = [HERE / "PROTOCOL.md", OUT / "TASKS.json", source]
    if method != "REFERENCE":
        extra.append(pair)
    tag = f"phase-v2323-west-east-full-{method.lower()}-20261205"

    def scoped_api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = f"V2323 eight-meter static West–East task, {method}."
        return transport_api(route, value=value)

    with locks():
        record.sync(selected + [source] + ([pair] if method != "REFERENCE" else []),
                    f"Record the Phase eight-meter static {method} result")
        record.transport.api = scoped_api
        try:
            record.archive(scope, tag, extra=extra + selected)
        finally:
            record.transport.api = transport_api

    with (OUT / "CLOSED_ASSIGNMENTS").open("a") as stream:
        stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {method}\n")
    if (terminal / "FAILURE.json").is_file():
        raise RuntimeError(f"V2323 {method} physical failure")
    if method == "REFERENCE" and read(terminal / "RESULT.json")["development_pose_arrival"]:
        assert all(read(terminal / name)["passed"] for name in
                   ("TRACE_AUDIT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json"))
        remote = read(ROOT / "runs" / (tag + "-transport") / "REMOTE_CLOSURE.json")
        local = selected + [terminal / "vehicle" / file for file in (
            "SETUP.json", "INITIAL_STATE.npz", "scene_model.mjb", "SENSORS.json.gz")]
        record.save(pair, record.transport.encoded({
            "local_inputs": {str(p.relative_to(ROOT)): record.transport.sha(p.read_bytes()) for p in local},
            "remote_reference_release_id": remote["release_id"],
            "remote_reference_archive_sha256": remote["archive_sha256"],
        }))


def drive(method):
    scope = OUT / KEY / method
    assert not scope.exists()
    unit = "phase-v2323-west-east-full-" + method.lower()
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"),
                    "2", unit, "660s", *service_environment(), "drive", method], check=True)
    systemctl = ["systemctl", "--user"]
    pid = subprocess.run(systemctl + ["show", unit, "-p", "MainPID", "--value"],
                         capture_output=True, text=True).stdout.strip()
    path = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and path.is_file():
        start = path.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{unit} {pid} {start} {boot}\n")
    while subprocess.run(systemctl + ["is-active", "--quiet", unit]).returncode == 0:
        time.sleep(3)
    terminal = scope / "drive"
    terminal.mkdir(parents=True, exist_ok=True)
    with (scope / "SERVICE.console").open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True)
    if not any((terminal / name).is_file() for name in NAMES[:2]):
        record.save(terminal / "FAILURE.json", record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "actual_native": None,
            "recorded_native": None, "formal_task": False,
        }))
    close(method)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    gate = ROOT / "REVIEW_PENDING"
    assert gate.read_text().startswith("V2323 global static queue closed.")
    assert (OUT / "PRIOR_REVIEW_GATE").read_text().startswith("V2322 static pair experiment closed.")
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat() + "\n")
    with locks():
        gate.rename(OUT / "PREPHYSICAL_REVIEW_GATE")
    try:
        record.transport.api = transport_api
        admitted = qualify()
        freeze()
        assert "REFERENCE" in admitted
        for method in METHODS:
            if method not in admitted:
                continue
            if datetime.now().astimezone() + timedelta(seconds=960) > DEADLINE:
                return
            allocated = int(subprocess.check_output(
                ["du", "-s", "--block-size=1", str(OUT)], text=True).split()[0])
            if allocated + 384 * 1024**2 > 2 * 1024**3:
                return
            if method != "REFERENCE" and not (OUT / KEY / "PAIR_READBACK.json").is_file():
                return
            drive(method)
    finally:
        with gate.open("x") as stream:
            stream.write("V2323 global static queue closed. Dynamic work awaits user review.\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
