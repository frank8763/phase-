"""Bind the east signed tape and run the native entry screen once."""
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
GRID = OUT / "grid"
PRIOR = RUNS / "v2682_east_signed_reference_audit"
ORIGINAL = RUNS / "v2681_east_signed_reference_physical"
QUALIFICATION = RUNS / "v2674_prospective_braked_reference_screen"
KEY = "east_offset_approach_bar"
WAVE = "phase-v2683-east-signed-native-entry"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare_grid():
    unit, ctl = WAVE + "-grid", ["systemctl", "--user"]
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "run.py"), "grid"], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    owner = OUT / "GRID_OWNER"
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        owner.write_text(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "grid.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    grid = GRID / "drive/PUBLIC_STATIC_GRID.json"
    assert grid.is_file()
    return [grid, console, *([owner] if owner.is_file() else [])]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PRIOR / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2682-east-signed-reference-audit"])
        if active.returncode and not (PRIOR / "QUEUE_EXIT").is_file():
            raise RuntimeError("The reference audit has no owned terminal state")
        time.sleep(2)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    audit_receipt = helper.receipt("phase-v2682-east-signed-reference-audit-readout")
    audit_proof = PRIOR / "SOURCE_READBACK.json"
    audit_result = PRIOR / "drive/RESULT.json"
    for path in (audit_proof, audit_result):
        binder.bound_git(base, path, audit_receipt)
    assert base.read(audit_result)["audited_observed_classification"] == "strict_arrival"
    static_proof = RUNS / "v2678_prospective_static_four_methods/SOURCE_READBACK.json"
    static_receipt = helper.receipt("phase-v2678-prospective-static-four-methods-summary")
    binder.bound_git(base, static_proof, static_receipt)
    inherited = base.read(audit_proof)["files"]
    for name, sha in base.read(static_proof)["files"].items():
        assert inherited.setdefault(name, sha) == sha, name
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [once, audit_proof, audit_result, audit_receipt, static_proof, static_receipt,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")), *prepare_grid()]
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze the signed native entries on the second independent static map", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "east", "saved", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    if not result.is_file():
        binder.bound_git(base, OUT / "drive/FAILURE.json", receipt)
        raise RuntimeError("The signed entry screen closed with a technical failure")
    binder.bound_git(base, result, receipt)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
