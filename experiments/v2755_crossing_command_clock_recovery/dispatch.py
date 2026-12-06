"""Bind the six archival traces and dispatch the saved-state speed sensitivity."""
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
ORIGINAL = RUNS / "v2753_matched_crossing_speed_sensitivity"
ORIGINAL_WAVE = "phase-v2753-matched-crossing-speed-sensitivity"
WAVE = "phase-v2755-crossing-command-clock-recovery"
CUTOFF = datetime.fromisoformat("2026-12-08T16:49:20+08:00").timestamp()
PRECEDING = "phase-v2754-first-speed-jsonl-binding-recovery"
WITNESSES = {
    "original_north": (RUNS / "v2719_north_mid_commitment", "phase-v2719-north-mid-commitment", "east", 4300, 400),
    "east": (RUNS / "v2734_east_dynamic_paired_transfer", "phase-v2734-east-dynamic-paired-transfer", "negative", 3880, 5),
    "north_offset": (RUNS / "v2748_north_offset_dynamic_paired_transfer", "phase-v2748-north-offset-dynamic-paired-transfer",
                     "negative", 3800, 160),
}


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_limit = time.monotonic() + 132500
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", PRECEDING]).returncode == 0:
        assert time.monotonic() < wait_limit
        time.sleep(8)
    assert time.time() + 850 < CUTOFF
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    old_exit = ORIGINAL / "QUEUE_EXIT"
    old_console = ORIGINAL / "saved-screen.console"
    old_failure = ORIGINAL / "drive/FAILURE.json"
    old_rep = helper.receipt(ORIGINAL_WAVE + "-readout")
    assert old_exit.read_text().strip() == "1" and (ORIGINAL / "QUEUE.once").is_file()
    assert "assert commands[:tick] == other_commands[:tick]" in old_console.read_text()
    for old_path in (old_console, old_failure):
        binder.bound_git(base, old_path, old_rep)
    sources = [old_exit, old_console, old_failure, old_rep, EXP / ORIGINAL.name / "run.py",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    inherited = {}

    def verify(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
        return base.read(path)

    for scope, wave, sign, tick, _ in WITNESSES.values():
        for method in ("rp-ccr", "rp-ccr-axis"):
            label = f"{sign}-{method}"
            receipt = helper.receipt(f"{wave}-{label}")
            index = indexer.indexed_members(base, receipt, token)
            drive = scope / label / "drive"
            source = scope / "SOURCE_READBACK.json"
            proof = verify(source, receipt, index)
            for name, digest in proof["files"].items():
                if name.startswith(("experiments/", "runtime/")) or Path(name).suffix == ".so":
                    assert inherited.setdefault(name, digest) == digest, name
            sources.extend((source, receipt))
            for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
                path = drive / name
                value = verify(path, receipt, index)
                assert value["passed"]
                if name == "RESULT.json":
                    assert value["physical_steps"] >= tick and value["stop_native"] == 2200
                sources.append(path)
            for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl"):
                path = drive / name
                verify_value = binder.bound_git(base, path, receipt)
                relative = str(path.relative_to(ROOT))
                assert index[relative] == verify_value["git_readback"]["files"][relative]
                sources.append(path)
            phase = base.read(drive / "RESULT.json")["phase"]
            zero = load(EXP / scope.name / "dispatch.py").ZERO / phase / "TASK.json"
            name = str(zero.relative_to(ROOT))
            assert inherited.setdefault(name, proof["files"][name]) == proof["files"][name]
            for name in ("BODY_COMMANDS.json", "CONTACTS.json.gz", "SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz"):
                relative = str((drive / "vehicle" / name).relative_to(ROOT))
                assert inherited.setdefault(relative, index[relative]) == index[relative]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Bind the three audited admission crossings for the fixed-curvature speed check", frozen, inherited)
    assert time.time() + 800 < CUTOFF
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console])
    binder.bound_git(base, result if result.is_file() else result.with_name("FAILURE.json"), receipt)
    data = base.read(result)
    assert set(data["witnesses"]) == set(WITNESSES)
    assert data["new_physical_steps"] == data["new_proposal_calls"] == data["new_formal_assignments"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
