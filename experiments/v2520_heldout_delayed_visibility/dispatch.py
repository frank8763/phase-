"""Freeze both held-out maps, admit one geometry child and verify its archive."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2520-heldout-delayed-visibility"
UNIT = WAVE + "-geometry"
PRIOR = RUNS / "v2515_heldout_dynamic_registration"
GEOMETRY = RUNS / "v2512_heldout_map_registration"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    static = RUNS / "v2519_heldout_layout_extension_four_methods"
    marker = static / "QUEUE_EXIT"
    until = time.monotonic()+18000
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2519-heldout-layout-extension-four-methods"]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    previous = helper.receipt("phase-v2515-heldout-dynamic-registration-readout")
    anchor = PRIOR / "drive/RESULT.json"
    binding.bound_git(base, anchor, previous)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    geometry = GEOMETRY / "drive/RESULT.json"
    geometry_receipt = helper.receipt("phase-v2512-heldout-map-registration-readout")
    binding.bound_git(base, geometry, geometry_receipt)
    registration = EXP / "v2515_heldout_dynamic_registration/REGISTRATION.json"
    binding.bound_git(base, registration, previous)
    source = [once, anchor, previous, geometry, geometry_receipt, registration,
              EXP / "v2355_crossing_a_visible_start/screen.py",
              *(HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py"))]
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the unchanged phases for the delayed visibility screen", proof)
    (OUT / "drive").mkdir()
    conda = "/home/linghu/miniconda3/envs/mk_mujoco/bin/python"
    launcher = EXP / "phase_cpu_partition/launch.sh"
    subprocess.run([str(launcher), "4", UNIT, "120s", conda, "-B", str(HERE / "screen.py")], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output([*ctl, "show", UNIT, "-p", "MainPID", "--value"], text=True).strip()
    path = Path("/proc") / pid / "stat"
    owner = OUT / "OWNED_CHILD"
    if pid.isdecimal() and path.is_file():
        ticks = path.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        owner.write_text(f"{UNIT} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", UNIT]).returncode == 0:
        time.sleep(2)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True)
    receipt = helper.publish(base, "readout", OUT, [*source, proof, console, *([owner] if owner.is_file() else [])])
    binding.bound_git(base, OUT / "drive/RESULT.json", receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
