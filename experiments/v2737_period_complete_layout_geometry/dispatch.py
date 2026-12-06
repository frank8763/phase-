"""Bind the original geometry decision, run the added grid and archive it."""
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
PRIOR = RUNS / "v2730_new_layout_actor_geometry"
REGISTRATION = EXP / PRIOR.name / "REGISTRATION.json"
WAVE = "phase-v2737-period-complete-layout-geometry"
UNIT = WAVE + "-geometry"
PRECEDING = ("phase-v2734-east-dynamic-paired-transfer", "phase-v2735-dynamic-layout-transfer-readout",
             "phase-v2736-east-saved-postbrake-screen")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    prior_receipt = helper.receipt("phase-v2730-new-layout-actor-geometry-readout")
    index = indexer.indexed_members(base, prior_receipt, token)
    prior_paths = [PRIOR / name for name in ("drive/RESULT.json", "SOURCE_READBACK.json", "REFERENCES.json")]
    for path in (REGISTRATION, *prior_paths):
        proof = binder.bound_git(base, path, prior_receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == index[name]
    source = [REGISTRATION, prior_receipt, *prior_paths, EXP / PRIOR.name / "screen.py", EXP / "v2370_b_phase_reference_geometry/screen.py",
              *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py"))]
    earlier, inherited, references = (base.read(path) for path in prior_paths)
    files = {}
    for key, entry in references.items():
        if earlier["cases"][key]["status"] != "phase_witness_missing":
            continue
        for filename in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz"):
            name = str(Path(entry["vehicle"]) / filename)
            files[name] = inherited["files"][name]
            assert binder.digest(record, ROOT / name) == files[name]
    assert len(files) == 9
    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_FREEZE.json", "OWNED_CHILD"))
    now = datetime.now(timezone.utc).isoformat()
    with once.open("x") as stream:
        stream.write(now + "\n")
    for path in source:
        files[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    record.save(frozen, record.transport.encoded({"frozen_utc": now, "files": files}))
    (OUT / "drive").mkdir()
    ctl = ["systemctl", "--user"]
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", UNIT, "150s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "screen.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", UNIT, "-p", "MainPID", "--value"], text=True).strip()
    process = Path(f"/proc/{pid}/stat")
    with owner.open("x") as stream:
        if pid.isdecimal() and process.is_file():
            ticks = process.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            stream.write(f"{UNIT} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", UNIT]).returncode == 0:
        time.sleep(2)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    assert result.is_file() and len(base.read(result)["cases"]) == 4
    while any(subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0 for unit in PRECEDING):
        time.sleep(8)
    for name, digest in files.items():
        assert binder.digest(record, ROOT / name) == digest
    receipt = helper.publish(base, "readout", OUT, [*source, once, frozen, owner, console])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
