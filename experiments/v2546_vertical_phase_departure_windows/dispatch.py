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
WAVE = "phase-v2546-vertical-phase-departure-windows"
UNIT = WAVE+"-geometry"
REFERENCE = RUNS/"v2519_heldout_layout_extension_four_methods/vertical_offset_corridor/REFERENCE/drive"
TRACE = REFERENCE/"vehicle/NATIVE_TRACE.npz"
BASELINE=RUNS/"v2544_heldout_vertical_actor_geometry"
REG=EXP/"v2544_heldout_vertical_actor_geometry/REGISTRATION.json"
EXTENSION=RUNS/"v2545_heldout_live_axis_ablation"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline=time.monotonic()+3550
    while not (EXTENSION/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet","phase-v2545-heldout-live-axis-ablation.service"]).returncode==0
        time.sleep(4)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    reference=helper.receipt("phase-v2519-heldout-layout-extension-four-methods-vertical-offset-corridor-reference")
    assert (RUNS/"v2519_heldout_layout_extension_four_methods/QUEUE_EXIT").read_text().strip()=="0"
    proof_paths=[REFERENCE/(name+".json") for name in ("RESULT","INDEPENDENT_AUDIT","REPLAY","TRACE_AUDIT")]
    for path in proof_paths:
        binding.bound_git(base,path,reference)
    assert base.read(proof_paths[0])["development_pose_arrival"] and base.read(proof_paths[0])["stop_native"]==2200
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    indexer=helper.load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    archive=indexer.indexed_members(base,reference,token)
    inputs={}
    for path in (TRACE,TRACE.with_name("INITIAL_STATE.npz"),TRACE.with_name("SETUP.json")):
        name=str(path.relative_to(ROOT))
        digest=binding.digest(record,path)
        assert archive[name]==digest
        inputs[name]=digest
    prior=BASELINE/"drive/RESULT.json"
    prior_receipt=helper.receipt("phase-v2544-heldout-vertical-actor-geometry-readout")
    binding.bound_git(base,prior,prior_receipt)
    assert base.read(prior)["geometry_pass"] and not base.read(prior)["physical_qualification_eligible"]
    once=OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source=[once,REG,prior,prior_receipt,reference,*proof_paths,EXP/"v2370_b_phase_reference_geometry/screen.py",
            EXP/"v2299_visible_crossing_reference/scene.py",
            *(HERE/name for name in ("PROTOCOL.md","screen.py","dispatch.py"))]
    proof=OUT/"SOURCE_READBACK.json"
    transfer.git_scope(base,record,source,"Freeze phase-specific geometric windows over one full actor period",proof,inputs)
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
