"""Publish inputs, own the prospective run, and verify its remote closure."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2351_online_causal_refuge"
SCOPE = OUT / "visible_crossing_B/REFUGE-ONLINE"
TAG = "phase-v2351-online-causal-refuge-20261206"
UNIT = "phase-v2351-online-refuge-drive"


def drive(base):
    env = [*base.service_environment()[:-1], str(HERE / "run.py")]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", UNIT, "720s", *env], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output(ctl+["show", UNIT, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{UNIT} {pid} {ticks} {boot}\n")
    while subprocess.run(ctl+["is-active", "--quiet", UNIT]).returncode == 0:
        time.sleep(2)
    console = OUT / "SERVICE.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    return console


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+1200
    spec = importlib.util.spec_from_file_location("phase_v2351_transport",
        ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    record = base.record
    parents = [ROOT / "runs" / f"phase-{name}-20261206-transport/REMOTE_CLOSURE.json" for name in (
        "v2349-causal-commitment-trigger", "v2348-causal-parked-crossing-branch", "v2332-visible-b-alt-rp-ccr-axis")]
    for path in parents:
        receipt = base.read(path)
        assert receipt["verified_members"] > 0
        for name, expected in receipt["git_readback"]["files"].items():
            assert record.transport.sha((ROOT / name).read_bytes()) == expected, name
    alt = ROOT / "runs/v2332_dynamic_alternate_phase"
    qualification = alt / "PREFLIGHT.json"
    paired = base.read(alt / "PAIR_READBACK.json")
    assert base.read(qualification)["passed"]
    assert record.transport.sha(qualification.read_bytes()) == paired["files"][str(qualification.relative_to(ROOT))]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    proof = OUT / "SOURCE_READBACK.json"
    record.save(OUT / "PREFLIGHT.json", qualification.read_bytes())
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")] + parents
    source += [OUT / "PREFLIGHT.json", alt / "PAIR_READBACK.json", alt / "TASKS.json"]
    source += [ROOT / name for name in ("experiments/v2346_crossing_certified_refuge_branch/run.py",
        "experiments/v2317_crossing_reacquire/recovery.py", "experiments/v2331_dynamic_axis_ablation/gates.py")]
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the prospective causal refuge controller from reset")
        record.save(proof, record.transport.encoded(record.readback(source)))
        assert time.monotonic()+840 < deadline
        gate.rename(saved)
    try:
        console = drive(base)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    path = SCOPE / "drive"
    path.mkdir(parents=True, exist_ok=True)
    if not any((path / name).is_file() for name in ("RESULT.json", "FAILURE.json")):
        record.save(path / "FAILURE.json", record.transport.encoded({"stage": "ONLINE_NO_TERMINAL_RECORD"}))
    names = (*base.NAMES, "LONG_CERTIFICATE.json", "LONG_ATTEMPTS.jsonl", "BRANCH_AUDIT.json", "TRAJECTORY_AUDIT.json")
    evidence = [path / name for name in names if (path / name).is_file()]
    extras = [*source, proof, console]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Long-commitment trigger executed online from reset on one instrumented dynamic task."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([*evidence, *extras], "Record the prospective dynamic controller from reset")
        record.transport.api = scoped
        record.archive(SCOPE, TAG, extra=evidence+extras)
    assert (path / "RESULT.json").is_file(), "The prospective run's failure is remotely archived"


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
