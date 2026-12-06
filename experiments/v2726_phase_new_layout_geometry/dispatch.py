"""Freeze the four geometry cases, launch on CPU4, then verify remote archives."""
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
WAVE = "phase-v2726-phase-new-layout-geometry"
UNIT = WAVE + "-geometry"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    now = datetime.now(timezone.utc).isoformat()
    once, freeze = OUT / "QUEUE.once", OUT / "SOURCE_FREEZE.json"
    sources = [*(HERE / name for name in ("PROTOCOL.md", "REGISTRATION.json", "screen.py", "dispatch.py")),
               *(EXP / name for name in ("v855_renewal_worker/KNOWN_FIELD.json", "v855_renewal_worker/exact_footprint.py",
                                         "v2394_north_south_static_course/screen.py", "v2282_paired_long_horizon/prepare_route.py"))]
    with once.open("x") as stream:
        stream.write(now + "\n")
    with freeze.open("x") as stream:
        json.dump({"frozen_utc": now, "files": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                                                for path in sources}}, stream, sort_keys=True)
        stream.write("\n")
    (OUT / "drive").mkdir()
    ctl = ["systemctl", "--user"]
    executable = "/home/linghu/miniconda3/envs/mk_mujoco/bin/python"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", UNIT, "420s",
                    executable, "-B", str(HERE / "screen.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", UNIT, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        tick = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("x") as stream:
            stream.write(f"{UNIT} {pid} {tick} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", UNIT]).returncode == 0:
        time.sleep(2)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    assert result.is_file(), "geometry child did not produce a complete case ledger"
    for unit in ("phase-v2722-north-mid-transport-resume", "phase-v2723-north-commitment-continuation-paper",
                 "phase-v2724-north-mid-restored-figure", "phase-v2725-north-reproduction-package"):
        while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
            time.sleep(5)

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    for name, sha in base.read(freeze)["files"].items():
        assert binder.digest(base.record, ROOT / name) == sha, name
    receipt = helper.publish(base, "readout", OUT, [*sources, once, freeze, console, OUT / "OWNED_CHILD"])
    binder.bound_git(base, result, receipt)
    assert len(base.read(result)["cases"]) == 4


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
