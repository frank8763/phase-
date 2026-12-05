"""Own the single frozen refuge branch through source and archive readback."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2346_crossing_certified_refuge_branch"
SCOPE = OUT / "visible_crossing_B/LONG-REFUGE"
TAG = "phase-v2346-crossing-certified-refuge-branch-20261206"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def isolated(base, action, wall):
    unit = f"phase-v2346-refuge-{action}"
    env = [*base.service_environment()[:-1], str(HERE / "run.py")]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", unit, f"{wall}s", *env, action], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output(ctl + ["show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        start = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{unit} {pid} {start} {boot}\n")
    while subprocess.run(ctl + ["is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / f"{action}.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    return console


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+1200
    base = load("phase_v2346_archive", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    parent = ROOT / "runs/phase-v2345-crossing-causal-refuge-screen-20261206-transport/REMOTE_CLOSURE.json"
    parent_receipt = base.read(parent)
    assert parent_receipt["verified_members"] > 0
    for name, expected in parent_receipt["git_readback"]["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == expected, name
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")] + [parent]
    source += [ROOT / name for name in ("experiments/v2345_crossing_causal_refuge_screen/screen.py",
        "runs/v2345_crossing_causal_refuge_screen/drive/RESULT.json", "experiments/v2305_crossing_brake/branch.py",
        "experiments/v2299_visible_crossing_reference/scene.py", "experiments/v2281_strong_common_comparison/independent_audit.py")]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    proof = OUT / "SOURCE_READBACK.json"
    gate = ROOT / "REVIEW_PENDING"
    saved_gate = OUT / "PRIOR_REVIEW_GATE"
    drive = SCOPE / "drive"
    preflight = OUT / "PREFLIGHT.json"
    barrier = OUT / "DRIVE_READBACK.json"
    extras = [*source, proof]
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the measured-root crossing refuge branch")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved_gate)
    try:
        extras.append(isolated(base, "preflight", 90))
        if preflight.is_file() and base.read(preflight)["passed"] and time.monotonic()+840 < deadline:
            extras.append(preflight)
            with base.locks():
                record.sync([preflight], "Bind the exact replay root and certified long forward action")
                record.save(barrier, record.transport.encoded(record.readback([preflight, *source])))
            extras.extend([barrier, isolated(base, "drive", 720)])
    finally:
        with base.locks():
            assert not gate.exists()
            saved_gate.rename(gate)

    drive.mkdir(parents=True, exist_ok=True)
    if not any((drive / name).is_file() for name in ("RESULT.json", "FAILURE.json")):
        failure = {"stage": "OWNED_SERVICE_EXIT_NO_TERMINAL" if barrier.is_file() else "PREFLIGHT_DID_NOT_QUALIFY",
                   "formal_task": False}
        if not barrier.is_file():
            failure["actual_native"] = 0
        record.save(drive / "FAILURE.json", record.transport.encoded(failure))
    evidence = [drive / name for name in (*base.NAMES, "BRANCH_CERTIFICATE.json", "BRANCH_AUDIT.json")
                if (drive / name).is_file()]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Actual measured-root dynamic crossing refuge branch, including complete physical stop."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([*evidence, *extras], "Record the measured-root dynamic refuge branch")
        record.transport.api = scoped
        record.archive(SCOPE, TAG, extra=evidence+extras)
    assert (drive / "RESULT.json").is_file(), "The branch failure has been archived"


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
