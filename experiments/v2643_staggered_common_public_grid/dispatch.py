"""Freeze the public geometry and run the Phase CPU4 raster qualification."""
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
NATIVE = RUNS / "v2634_staggered_signed_native_zero"
STATIC_ROOT = NATIVE / "staggered_partition"
RECOVERY = RUNS / "v2642_staggered_terminal_audit_read_paths"
WAVE = "phase-v2643-staggered-common-public-grid"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user"]
    while not (RECOVERY / "QUEUE_EXIT").is_file():
        if subprocess.run([*ctl, "is-active", "--quiet",
                           "phase-v2642-staggered-terminal-audit-read-paths.service"]).returncode:
            raise RuntimeError("The independent reference audit has no owned terminal state")
        time.sleep(5)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(NATIVE)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    native_receipt = helper.receipt("phase-v2634-staggered-signed-native-zero-readout")
    task, public = (STATIC_ROOT / name for name in ("TASK.json", "PUBLIC_MAP.json"))
    for path in (task, public):
        binder.bound_git(base, path, native_receipt)
    indexed = indexer.indexed_members(base, native_receipt, token)
    inherited = {}
    for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz"):
        path = STATIC_ROOT / "REFERENCE/drive/vehicle" / name
        relative = str(path.relative_to(ROOT))
        inherited[relative] = indexed[relative]
        assert binder.digest(record, path) == inherited[relative]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py")]
    failed = RUNS / "v2640_staggered_common_public_grid"
    assert (failed / "QUEUE_EXIT").read_text().strip() == "1" and not (failed / "QUEUE.once").exists()
    previous = EXP / failed.name
    assert (previous / "screen.py").read_bytes() == (HERE / "screen.py").read_bytes()
    sources.extend((native_receipt, task, public, failed / "ENTRY_FAILURE.console", failed / "QUEUE_EXIT",
                    previous / "PROTOCOL.md", previous / "dispatch.py"))
    sources.extend(EXP / name for name in ("v1331_common_static_map/PUBLIC_STATIC_GRID.json",
                   "v855_renewal_worker/KNOWN_FIELD.json", "v1966_rpp_current_interface/current_map.py",
                   "v2032_mppi_first_common_parallel/current_map.py", "v1370_overnight_controller_matrix/rpp_default_params.json",
                   "v1344_causal_night_entry/coherent_mppi_causal_params.json"))

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze the exact staggered public raster and original native costmap frontends", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    owner, unit = OUT / "OWNED_CHILD", WAVE + "-geometry"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "90s", *command], check=True)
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
    outputs = [OUT / "drive" / name for name in ("PUBLIC_STATIC_GRID.json", "RPP_ROOT_COSTMAP.json", "MPPI_ROOT_COSTMAP.json")
               if (OUT / "drive" / name).is_file()]
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, owner, *outputs])
    result = OUT / "drive/RESULT.json"
    for path in [result, *outputs]:
        binder.bound_git(base, path, receipt)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
