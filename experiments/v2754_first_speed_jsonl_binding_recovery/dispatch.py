"""Bind the same unused first-root screen after the archived JSONL failure."""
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
ORIGINAL = RUNS / "v2752_south_west_first_speed_diagnostic"
ORIGINAL_WAVE = "phase-v2752-south-west-first-speed-diagnostic"
WAVE = "phase-v2754-first-speed-jsonl-binding-recovery"
CUTOFF = datetime.fromisoformat("2026-12-08T15:47:04+08:00").timestamp()
LAYOUTS = {
    "south": (RUNS / "v2746_south_dynamic_paired_transfer", "phase-v2746-south-dynamic-paired-transfer"),
    "west": (RUNS / "v2747_west_dynamic_paired_transfer", "phase-v2747-west-dynamic-paired-transfer"),
}
STATIONARY_WAVE = "phase-v2742-supplemental-stationary-dispatch-recovery"
STATIONARY = RUNS / "v2742_supplemental_stationary_dispatch_recovery"
PREDECESSORS = ("phase-v2748-north-offset-dynamic-paired-transfer", "phase-v2749-supplemental-dynamic-transfer-readout",
                "phase-v2750-supplemental-dynamic-paper-integration", "phase-v2751-supplemental-matched-bound-readout",
                "phase-v2753-matched-crossing-speed-sensitivity")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_limit = time.monotonic() + 130500
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0 for unit in PREDECESSORS):
        assert time.monotonic() < wait_limit
        time.sleep(8)
    assert time.time() + 850 < CUTOFF
    old_exit = ORIGINAL / "QUEUE_EXIT"
    assert old_exit.read_text().strip() == "1"
    assert not any((ORIGINAL / name).exists() for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json", "drive"))
    failure_console = OUT / "ORIGINAL_BIND_FAILURE.console"
    console_bytes = subprocess.check_output(["journalctl", "--user", "-u", ORIGINAL_WAVE, "--no-pager", "-o", "cat"])
    assert b"JSONDecodeError: Extra data" in console_bytes and b"verify(path, receipt, index)" in console_bytes
    with failure_console.open("xb") as stream:
        stream.write(console_bytes)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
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
    sources = [old_exit, failure_console, EXP / ORIGINAL.name / "run.py", EXP / ORIGINAL.name / "dispatch.py",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    inherited = {}

    def verify(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
        if path.suffix == ".json":
            return base.read(path)
        return proof

    for scope, unit in LAYOUTS.values():
        close(scope)
        summary, source = (scope / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
        receipt = helper.receipt(unit + "-summary")
        index = indexer.indexed_members(base, receipt, token)
        data = verify(summary, receipt, index)
        assert data["motion_block_cap"] == 2100 and data["anchor"] == "natural_reset_2200"
        for name, digest in verify(source, receipt, index)["files"].items():
            assert inherited.setdefault(name, digest) == digest, name
        sources.extend((summary, source, receipt))
        for sign in ("positive", "negative"):
            phase = data["arms"][f"{sign}-rp-ccr"]["phase"]
            root_receipt = helper.receipt(f"{STATIONARY_WAVE}-{phase.replace('_', '-')}-full-stop")
            root_index = indexer.indexed_members(base, root_receipt, token)
            anchor = STATIONARY / phase / "REFERENCE/drive"
            assert verify(anchor / "RESULT.json", root_receipt, root_index)["new_physical_steps"] == 2200
            sources.append(root_receipt)
            for name in ("BODY_COMMANDS.json", "CONTACTS.json.gz", "SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz"):
                path = str((anchor / "vehicle" / name).relative_to(ROOT))
                assert inherited.setdefault(path, root_index[path]) == root_index[path]
            for method in ("rp-ccr", "rpp"):
                label = f"{sign}-{method}"
                row = data["arms"][label]
                assert row["phase"] == phase and row["classification"] in ("strict_arrival", "safety_refusal", "other_nonarrival")
                receipt = helper.receipt(f"{unit}-{label}")
                index = indexer.indexed_members(base, receipt, token)
                assert row["release_id"] == base.read(receipt)["release_id"]
                drive = scope / label / "drive"
                for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
                    path = drive / name
                    assert verify(path, receipt, index)["passed"]
                    sources.append(path)
                for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl"):
                    path = drive / name
                    verify(path, receipt, index)
                    sources.append(path)
                sources.append(receipt)
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Bind the eight audited first requests for matched speed analysis", frozen, inherited)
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
    assert data["new_physical_steps"] == data["new_proposal_calls"] == data["new_formal_assignments"] == 0
    assert set(data["layouts"]) == set(LAYOUTS)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
