"""Dispatch the one qualified parked-state branch and verify its archive."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2348_causal_parked_crossing_branch"
SCOPE = OUT / "visible_crossing_B/CAUSAL-LONG-REFUGE"
TAG = "phase-v2348-causal-parked-crossing-branch-20261206"


def isolated(base, action, seconds):
    unit = f"phase-v2348-parked-{action}"
    environment = [*base.service_environment()[:-1], str(HERE / "run.py"), action]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", unit, f"{seconds}s",
                    *environment], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output(ctl + ["show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{unit} {pid} {ticks} {boot}\n")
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
    spec = importlib.util.spec_from_file_location("phase_v2348_transport",
        ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    record = base.record
    parents = [ROOT / "runs" / f"phase-{name}-20261206-transport/REMOTE_CLOSURE.json" for name in (
        "v2347-crossing-causal-recovery-roots", "v2346-crossing-certified-refuge-branch", "v2332-visible-b-alt-rp-ccr-axis")]
    for parent in parents:
        receipt = base.read(parent)
        assert receipt["verified_members"] > 0
        for path, expected in receipt["git_readback"]["files"].items():
            assert record.transport.sha((ROOT / path).read_bytes()) == expected, path
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")] + parents
    source += [ROOT / name for name in ("experiments/v2346_crossing_certified_refuge_branch/run.py",
        "runs/v2347_crossing_causal_recovery_roots/drive/RESULT.json", "runs/v2332_dynamic_alternate_phase/TASKS.json")]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    gate, saved_gate = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    proof, preflight, barrier = (OUT / name for name in ("SOURCE_READBACK.json", "PREFLIGHT.json", "DRIVE_READBACK.json"))
    extras = [*source, proof]
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the causal parked-state refuge branch")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved_gate)
    try:
        extras.append(isolated(base, "preflight", 90))
        if preflight.is_file() and base.read(preflight)["passed"] and time.monotonic()+840 < deadline:
            extras.append(preflight)
            with base.locks():
                record.sync([preflight], "Bind the exact causal root and certified forward action")
                record.save(barrier, record.transport.encoded(record.readback([preflight, *source])))
            extras.extend([barrier, isolated(base, "drive", 720)])
    finally:
        with base.locks():
            assert not gate.exists()
            saved_gate.rename(gate)

    drive = SCOPE / "drive"
    drive.mkdir(parents=True, exist_ok=True)
    if not any((drive / name).is_file() for name in ("RESULT.json", "FAILURE.json")):
        failure = {"stage": "SERVICE_EXIT_NO_TERMINAL" if barrier.is_file() else "PREFLIGHT_DID_NOT_QUALIFY",
                   "formal_task": False}
        if not barrier.is_file():
            failure["actual_native"] = 0
        record.save(drive / "FAILURE.json", record.transport.encoded(failure))
    evidence = [drive / name for name in (*base.NAMES, "BRANCH_CERTIFICATE.json", "BRANCH_AUDIT.json")
                if (drive / name).is_file()]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Actual causal-prefix crossing branch from the measured parked state."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([*evidence, *extras], "Record the causal parked-state crossing branch")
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
