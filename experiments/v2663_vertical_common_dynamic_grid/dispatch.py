"""Bind both measured vertical maps and launch one isolated CPU4 grid check."""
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
PHYSICAL = RUNS / "v2662_staggered_matched_forward_continuation"
PARENT = RUNS / "v2599_vertical_native_matched_commitment"
GEOMETRY = RUNS / "v2625_vertical_rpccr_tracking_transfer_geometry"
ROOTS = {"east": 17315, "west": 12515}
WAVE = "phase-v2663-vertical-common-dynamic-grid"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user"]
    while not (PHYSICAL / "QUEUE_EXIT").is_file():
        if subprocess.run([*ctl, "is-active", "--quiet",
                           "phase-v2662-staggered-matched-forward-continuation.service"]).returncode:
            raise RuntimeError("The static physical queue has no owned terminal record")
        time.sleep(5)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for parent in (PARENT, GEOMETRY):
        assert (parent / "QUEUE.once").is_file()
        closed(parent)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    geometry_receipt = helper.receipt("phase-v2625-vertical-rpccr-tracking-transfer-geometry-readout")
    routes = GEOMETRY / "drive/RESULT.json"
    binder.bound_git(base, routes, geometry_receipt)
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py")]
    sources.extend((geometry_receipt, routes))
    common_receipt = helper.receipt("phase-v2643-staggered-common-public-grid-readout")
    sources.append(common_receipt)
    for name in ("v2643_staggered_common_public_grid/dispatch.py", "v2643_staggered_common_public_grid/screen.py",
                 "v1331_common_static_map/PUBLIC_STATIC_GRID.json", "v855_renewal_worker/KNOWN_FIELD.json",
                 "v1966_rpp_current_interface/current_map.py", "v2032_mppi_first_common_parallel/current_map.py",
                 "v1370_overnight_controller_matrix/rpp_default_params.json",
                 "v1344_causal_night_entry/coherent_mppi_causal_params.json"):
        path = EXP / name
        binder.bound_git(base, path, common_receipt)
        sources.append(path)

    inherited = {}
    for phase, steps in ROOTS.items():
        initial = helper.receipt(f"phase-v2599-vertical-native-matched-commitment-{phase}-rp-ccr-physical")
        drive = PARENT / f"{phase}-rp-ccr/drive"
        for name in ("RESULT.json", "REPLAY.json", "CAUSAL_AUDIT.json"):
            path = drive / name
            binder.bound_git(base, path, initial)
            sources.append(path)
        assert base.read(drive / "RESULT.json")["physical_steps"] == steps
        assert base.read(drive / "REPLAY.json")["passed"] and base.read(drive / "CAUSAL_AUDIT.json")["passed"]
        indexed = indexer.indexed_members(base, initial, token)
        for name in ("SETUP.json", "NATIVE_TRACE.npz", "SENSORS.json.gz"):
            path = drive / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            inherited[relative] = indexed[relative]
            assert binder.digest(record, path) == inherited[relative]
        sources.append(initial)

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sorted(set(sources)), "Freeze actual vertical-offset geometry and native frontend costmap parity", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    owner, unit = OUT / "OWNED_CHILD", WAVE + "-geometry"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "120s", *command], check=True)
        pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path(f"/proc/{pid}/stat")
        if pid.isdecimal() and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            owner.write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    outputs = [path for path in (OUT / "drive").glob("*.json") if path.name != "RESULT.json"]
    archive = helper.publish(base, "readout", OUT, [*set(sources), remote, console, owner, *outputs])
    result = OUT / "drive/RESULT.json"
    for path in [result, *outputs]:
        binder.bound_git(base, path, archive)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
