"""Bind measured drift and the original map, then run CPU4 geometry once."""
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
SOURCE = RUNS / "v2517_heldout_layout_extension"
MEASURED = RUNS / "v2577_vertical_west_measured_brake_nodes"
WAVE = "phase-v2578-vertical-local-tracking-reserve"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (SOURCE, MEASURED):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binding = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py")]
    sources.extend(EXP / name for name in ("v2394_north_south_static_course/screen.py",
                   "v855_renewal_worker/exact_footprint.py", "v2282_paired_long_horizon/prepare_route.py"))
    sources.append(ROOT / "docs/PHASE_VERTICAL_WEST_COMMITMENT_20261206.md")
    for artifact, tag in ((SOURCE, "phase-v2517-heldout-layout-extension-readout"),
                          (MEASURED, "phase-v2577-vertical-west-measured-brake-nodes-readout")):
        receipt = helper.receipt(tag)
        result = artifact / "drive/RESULT.json"
        binding.bound_git(base, result, receipt)
        sources.extend((result, receipt))
    failed = base.read(MEASURED / "drive/RESULT.json")
    assert failed["passed"] and failed["original_refusal_exact"]
    assert not any(root["eligible_for_followup"] for root in failed["roots"])
    assert .07 <= max(abs(row["actual_minus_modeled_xy_m"][0]) for row in failed["roots"]) < .08
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze a local measured-drift tracking reserve on the original vertical map", remote)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = WAVE + "-geometry"
    owner = OUT / "OWNED_CHILD"
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py"), "vertical-reserve", "screen"]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s", *command], check=True)
        ctl = ["systemctl", "--user"]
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
            saved.rename(gate)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, *([owner] if owner.is_file() else [])])
    result = OUT / "drive/RESULT.json"
    binding.bound_git(base, result, receipt)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
