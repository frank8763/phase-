"""Freeze and independently archive the new geometry intake."""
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
WAVE = "phase-v2805-staggered-opening-geometry"
GEOMETRY_SOURCE = EXP / "v2726_phase_new_layout_geometry/screen.py"
PARENT = RUNS / "v2804_east_dynamic_terminal_paper"
CTL = ["systemctl", "--user"]


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    prior = helper.receipt("phase-v2804-east-dynamic-terminal-paper-readout")
    verify(base, indexer, token, prior, [PARENT / "drive/RESULT.json"])
    once, source, owner = (OUT / key for key in ("QUEUE.once", "SOURCE_FREEZE.json", "OWNED_CHILD"))
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    all_sources = [once, prior, GEOMETRY_SOURCE, *(HERE / k for k in ("PROTOCOL.md", "REGISTRATION.json", "screen.py", "dispatch.py")),
        *(EXP / k for k in ("v855_renewal_worker/KNOWN_FIELD.json", "v855_renewal_worker/exact_footprint.py",
                            "v2394_north_south_static_course/screen.py", "v2282_paired_long_horizon/prepare_route.py"))]
    freeze(base, record, all_sources, "Freeze four staggered opening layouts and the original geometry intake", source)

    drive = OUT / "drive"
    drive.mkdir()
    unit = WAVE + "-geometry"
    command = [str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "420s",
               "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "screen.py")]
    subprocess.run(command, check=True)
    pid = subprocess.check_output([*CTL, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    identity = ""
    proc = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and proc.is_file():
        ticks = proc.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        identity = f"{unit} {pid} {ticks} {boot}\n"
    owner.write_text(identity)
    while subprocess.run([*CTL, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = drive / "RESULT.json"
    receipt = helper.publish(base, "readout", OUT, [*all_sources, source, owner, console])
    if not result.is_file():
        verify(base, indexer, token, receipt, [drive / "FAILURE.json"])
        raise RuntimeError("The geometry child did not provide a terminal case ledger")
    verify(base, indexer, token, receipt, [result, source])
    evidence = base.read(result)
    registration = base.read(HERE / "REGISTRATION.json")
    assert [case["task"]["layout_id"] for case in evidence["cases"]] == [case["id"] for case in registration["cases"]]
    assert evidence["new_physical_steps"] == evidence["new_formal_assignments"] == 0
    for case in evidence["cases"]:
        if case["status"] == "PLANNED_FULL_POSE":
            assert case["continuous_clearance_m"] >= registration["design_floor_m"]
            assert case["planned_end_goal_distance_m"] <= .32 and case["planned_end_heading_error_rad"] <= .10


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
