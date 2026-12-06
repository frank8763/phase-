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
WAVE = "phase-v2527-heldout-dynamic-delay-from-archived-grid"
UNIT = WAVE + "-geometry"
GEOMETRY = RUNS / "v2515_heldout_dynamic_registration/drive/RESULT.json"
REG = EXP / "v2515_heldout_dynamic_registration/REGISTRATION.json"
REFERENCE = RUNS / "v2514_heldout_static_four_methods/south_offset_gate/REFERENCE/drive"
TRACE = REFERENCE / "vehicle/NATIVE_TRACE.npz"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    previous = helper.receipt("phase-v2515-heldout-dynamic-registration-readout")
    reference = helper.receipt("phase-v2514-heldout-static-four-methods-south-offset-gate-reference")
    for path in (GEOMETRY, REG):
        binding.bound_git(base, path, previous)
    for name in ("RESULT", "INDEPENDENT_AUDIT", "REPLAY", "TRACE_AUDIT"):
        binding.bound_git(base, REFERENCE/(name+".json"), reference)
    indexer = helper.load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    members = indexer.indexed_members(base, reference, token)
    inputs = {}
    for path in (TRACE, TRACE.with_name("INITIAL_STATE.npz")):
        name = str(path.relative_to(ROOT))
        sha = binding.digest(record, path)
        assert members[name] == sha, name
        inputs[name] = sha
    failed = RUNS/"v2525_heldout_dynamic_shared_delay"
    failed_receipt = helper.receipt("phase-v2525-heldout-dynamic-shared-delay-readout")
    assert (failed/"QUEUE_EXIT").read_text().strip() == "1"
    assert not (failed/"drive/RESULT.json").exists()
    binding.bound_git(base, failed/"geometry.console", failed_receipt)
    assert "AssertionError" in (failed/"geometry.console").read_text()
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, GEOMETRY, REG, previous, reference, failed/"geometry.console",
              failed/"QUEUE_EXIT", failed_receipt,
              REFERENCE/"RESULT.json", EXP/"v2370_b_phase_reference_geometry/screen.py",
              *(HERE/name for name in ("PROTOCOL.md", "screen.py", "dispatch.py"))]
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the archived-grid derivation and spot-check for a single shared delay",
                       proof, inputs)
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
