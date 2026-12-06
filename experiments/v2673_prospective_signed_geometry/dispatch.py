"""Queue the signed geometry candidate screen and its verified archive."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2673-prospective-signed-geometry"
UNIT = WAVE + "-geometry"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    prior = ROOT / json.loads((HERE / "REGISTRATION.json").read_text())["prior_geometry"]
    sources = [prior, *(HERE / name for name in ("PROTOCOL.md", "REGISTRATION.json", "screen.py", "dispatch.py")),
               *(EXP / name for name in ("v2633_static_signed_pose_goal_geometry/screen.py",
                                         "v2633_static_signed_pose_goal_geometry/dispatch.py",
                                         "v2394_north_south_static_course/screen.py",
                                         "v855_renewal_worker/exact_footprint.py", "v2282_paired_long_horizon/prepare_route.py"))]
    once, freeze = OUT / "QUEUE.once", OUT / "SOURCE_FREEZE.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    with freeze.open("x") as stream:
        json.dump({"files": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                             for path in sources}}, stream, sort_keys=True)
        stream.write("\n")
    (OUT / "drive").mkdir()
    ctl = ["systemctl", "--user"]
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", UNIT, "420s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "screen.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", UNIT, "-p", "MainPID", "--value"], text=True).strip()
    process = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and process.is_file():
        ticks = process.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{UNIT} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", UNIT]).returncode == 0:
        time.sleep(2)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    assert result.is_file(), "signed geometry did not write a complete ledger"
    for running in ("phase-v2670-prospective-four-method-layouts", "phase-v2672-prospective-static-reference",
                    "phase-v2671-vertical-equal-long-four-methods"):
        while subprocess.run([*ctl, "is-active", "--quiet", running]).returncode == 0:
            time.sleep(5)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    upstream = helper.receipt("phase-v2670-prospective-four-method-layouts-readout")
    binder.bound_git(base, prior, upstream)
    for name, sha in base.read(freeze)["files"].items():
        assert binder.digest(base.record, ROOT / name) == sha, name
    receipt = helper.publish(base, "readout", OUT, [*sources, once, freeze, console, upstream, OUT / "OWNED_CHILD"])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
