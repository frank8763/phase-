"""Bind the failed entry and schedule its unused saved-root queries."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
ORIGINAL = RUNS / "v2741_east_stopped_root_replanning"
PRECEDING = "phase-v2742-supplemental-stationary-dispatch-recovery"
WAVE = "phase-v2743-east-stopped-root-import-recovery"
ORIGINAL_WAVE = "phase-v2741-east-stopped-root-replanning"
OUT = RUNS / HERE.name
CUTOFF = datetime.fromisoformat("2026-12-07T17:47:20+08:00").timestamp()


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


registered = load(EXP / ORIGINAL.name / "dispatch.py")
EAST, FULL = registered.EAST, registered.FULL


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", PRECEDING]).returncode == 0:
        assert time.time() + 1100 < CUTOFF
        time.sleep(8)
    old_queue, old_exit, old_owner, old_source, old_console = (
        ORIGINAL / name for name in ("QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD", "SOURCE_READBACK.json", "saved-screen.console")
    )
    assert old_exit.read_text().strip() == "1"
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for unit, pid, ticks, boot in (line.split() for line in old_owner.read_text().splitlines()):
        process = Path(f"/proc/{pid}/stat")
        if process.is_file():
            assert boot != boot_id or process.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit
    assert "ModuleNotFoundError: No module named 'rpccr_planner'" in old_console.read_text()
    assert not (ORIGINAL / "drive/RESULT.json").exists()
    assert not list(ORIGINAL.glob("*/**/PROPOSALS.json"))
    assert not list(ORIGINAL.glob("*/**/CANDIDATES.jsonl"))

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    original_receipt = helper.receipt(f"{ORIGINAL_WAVE}-readout")
    index = indexer.indexed_members(base, original_receipt, token)
    failure = ORIGINAL / "drive/FAILURE.json"
    for path in (failure, old_queue, old_owner, old_source, old_console):
        proof = binder.bound_git(base, path, original_receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
    inherited = base.read(old_source)["files"]
    assert all(binder.digest(record, ROOT / name) == digest for name, digest in inherited.items())
    sources = [failure, old_queue, old_exit, old_owner, old_source, old_console, original_receipt,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    assert time.time() + 1100 < CUTOFF
    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Bind the original native solver imports for the unused east stopped-root screen", frozen, inherited)
    assert time.time() + 1050 < CUTOFF
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    proposals = sorted(OUT.glob("*/*/PROPOSALS.json"))
    candidates = sorted(OUT.glob("*/*/CANDIDATES.jsonl"))
    files = proposals + candidates
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *files])
    binder.bound_git(base, result if result.is_file() else result.with_name("FAILURE.json"), receipt)
    assert result.is_file() and base.read(result)["new_physical_steps"] == 0
    assert len(proposals) == len(candidates) == len(FULL) * 5
    for path in files:
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
