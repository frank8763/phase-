"""Bind the measured root, then qualify static re-entry on Phase CPU4."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2611-vertical-rpp-geometric-reentry"
PARENT = RUNS / "v2606_vertical_continuation_readback_recovery"
ROOT_DRIVE = PARENT / "west-rpp/drive"
BEFORE = RUNS / "v2609_vertical_geometry_timing_salvage"
TASK = RUNS / "v2580_vertical_reserved_route_dynamic_transfer/horizontal_west_limit/TASK.json"
PLANNER = EXP / "v2394_north_south_static_course/screen.py"
DISTANCES = (.48, .84)
CURVATURES = (0., -.50, .50)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for path in (PARENT, BEFORE):
        assert (path / "QUEUE.once").is_file()
        closed(path)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py")]
    sources.extend((PLANNER, EXP / "v855_renewal_worker/exact_footprint.py", EXP / "v2282_paired_long_horizon/prepare_route.py"))
    original = helper.receipt("phase-v2606-vertical-continuation-readback-recovery-west-rpp-physical")
    diagnostic = helper.receipt("phase-v2609-vertical-geometry-timing-salvage-readout")
    task_receipt = helper.receipt("phase-v2580-vertical-reserved-route-dynamic-transfer-horizontal-west-limit")
    for receipt, metadata in ((original, [ROOT_DRIVE / "RESULT.json", ROOT_DRIVE / "CAUSAL_AUDIT.json"]),
                              (diagnostic, [BEFORE / "drive/RESULT.json"]), (task_receipt, [TASK])):
        sources.extend((receipt, *metadata))
        for path in metadata:
            binder.bound_git(base, path, receipt)
    assert base.read(ROOT_DRIVE / "RESULT.json")["physical_steps"] == 15515
    assert base.read(ROOT_DRIVE / "CAUSAL_AUDIT.json")["passed"]
    assert base.read(BEFORE / "drive/RESULT.json")["roots"]["RPP"]["eligible_count"] == 0
    indexed = indexer.indexed_members(base, original, token)
    inherited = {}
    for filename in ("SETUP.json", "NATIVE_TRACE.npz"):
        path = ROOT_DRIVE / "vehicle" / filename
        relative = str(path.relative_to(ROOT))
        assert binder.digest(record, path) == indexed[relative]
        inherited[relative] = indexed[relative]
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    freeze(base, record, [*sources, once], "Freeze the measured-pose geometric re-entry comparison", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    owner = OUT / "OWNED_CHILD"
    unit = WAVE + "-geometry"
    ctl = ["systemctl", "--user"]
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "480s", *command], check=True)
        pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path(f"/proc/{pid}/stat")
        if pid.isdecimal() and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            owner.write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run(ctl + ["is-active", "--quiet", unit]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    receipt = helper.publish(base, "readout", OUT, [*sources, once, remote, console, owner])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
