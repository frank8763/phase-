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
WAVE = "phase-v2515-heldout-dynamic-registration"
UNIT = WAVE + "-geometry"
PARENT = RUNS / "v2514_heldout_static_four_methods"
PARENT_WAVE = "phase-v2514-heldout-static-four-methods"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    marker = RUNS / "v2516_heldout_static_readout/QUEUE_EXIT"
    until = time.monotonic()+6050
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2516-heldout-static-readout"]).returncode == 0
        time.sleep(8)
    assert marker.read_text().strip() == "0"
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    summary_path = PARENT / "SUMMARY/drive/RESULT.json"
    previous = helper.receipt(PARENT_WAVE + "-summary")
    binding.bound_git(base, summary_path, previous)
    scene = base.read(HERE / "REGISTRATION.json")
    task = scene["layout_id"]
    summary = base.read(summary_path)["layouts"][task]
    assert summary["reference"] == "strict_arrival" and summary["reference_certificate"] == "admitted"
    reference_tag = PARENT_WAVE + "-" + task.replace("_", "-") + "-reference"
    reference = helper.receipt(reference_tag)
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    index = indexer.indexed_members(base, reference, token)
    drive = PARENT / task / "REFERENCE/drive"
    names = [*(drive / (name+".json") for name in ("RESULT","TRACE_AUDIT","REPLAY","INDEPENDENT_AUDIT")),
             *(drive / "vehicle" / name for name in ("SETUP.json","NATIVE_TRACE.npz","INITIAL_STATE.npz"))]
    inherited = {}
    for path in names:
        key = str(path.relative_to(ROOT))
        assert binding.digest(record, path) == index[key]
        inherited[key] = index[key]
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, previous, reference, summary_path, *(HERE / name for name in
              ("REGISTRATION.json", "PROTOCOL.md", "screen.py", "dispatch.py"))]
    source += [EXP / name for name in ("v2370_b_phase_reference_geometry/screen.py",
               "v2299_visible_crossing_reference/scene.py", "v2355_crossing_a_visible_start/screen.py")]
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the new-map actor phases and waits before geometry", proof, inherited)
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
