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
WAVE = "phase-v2517-heldout-layout-extension"
UNIT = WAVE + "-geometry"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    prior = RUNS / "v2515_heldout_dynamic_registration"
    until = time.monotonic()+6850
    marker = prior / "QUEUE_EXIT"
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2515-heldout-dynamic-registration"]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(prior)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    previous = helper.receipt("phase-v2515-heldout-dynamic-registration-readout")
    anchor = prior / "drive/RESULT.json"
    binding.bound_git(base, anchor, previous)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, anchor, previous, *(HERE / name for name in
              ("REGISTRATION.json", "PROTOCOL.md", "screen.py", "dispatch.py"))]
    source += [EXP / name for name in ("v855_renewal_worker/KNOWN_FIELD.json",
               "v855_renewal_worker/exact_footprint.py", "v2394_north_south_static_course/screen.py",
               "v2282_paired_long_horizon/prepare_route.py")]
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze both independent layout variants before geometry", proof)
    (OUT / "drive").mkdir()
    conda = "/home/linghu/miniconda3/envs/mk_mujoco/bin/python"
    launcher = EXP / "phase_cpu_partition/launch.sh"
    subprocess.run([str(launcher), "4", UNIT, "180s", conda, "-B", str(HERE / "screen.py")], check=True)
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
