"""Bind the six full-history tapes to the saved-state speed screen."""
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
WAVE = "phase-v2756-admitted-prefix-speed-screen"
PRECEDING = "phase-v2755-crossing-command-clock-recovery"
PARENT = RUNS / "v2749_supplemental_dynamic_transfer_readout"
PARENT_TAG = "phase-v2749-supplemental-dynamic-transfer-readout-readout"
LAYOUTS = {
    "south": (RUNS / "v2746_south_dynamic_paired_transfer", "phase-v2746-south-dynamic-paired-transfer"),
    "west": (RUNS / "v2747_west_dynamic_paired_transfer", "phase-v2747-west-dynamic-paired-transfer"),
    "north_offset": (RUNS / "v2748_north_offset_dynamic_paired_transfer", "phase-v2748-north-offset-dynamic-paired-transfer"),
}
VALID = ("strict_arrival", "safety_refusal", "other_nonarrival")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_limit = time.monotonic() + 133500
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", PRECEDING]).returncode == 0:
        assert time.monotonic() < wait_limit
        time.sleep(8)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    close(PARENT)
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
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    inherited = {}

    def verify(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]

    parent_result = PARENT / "drive/RESULT.json"
    parent_receipt = helper.receipt(PARENT_TAG)
    verify(parent_result, parent_receipt, indexer.indexed_members(base, parent_receipt, token))
    all_arms = base.read(parent_result)["arms"]
    sources.extend((parent_result, parent_receipt))
    inputs = {}
    for layout, (scope, wave) in LAYOUTS.items():
        close(scope)
        phases = {}
        for sign in ("positive", "negative"):
            label = f"{sign}-rp-ccr"
            arm = all_arms[layout][label]
            phases[sign] = arm["classification"] in VALID
            if not phases[sign]:
                continue
            drive = scope / label / "drive"
            receipt = helper.receipt(f"{wave}-{label}")
            index = indexer.indexed_members(base, receipt, token)
            assert arm["release_id"] == base.read(receipt)["release_id"]
            source = scope / "SOURCE_READBACK.json"
            verify(source, receipt, index)
            sources.extend((source, receipt))
            for name, digest in base.read(source)["files"].items():
                if name.startswith(("experiments/", "runtime/")) or Path(name).suffix == ".so" or name.endswith("/TASK.json"):
                    assert inherited.setdefault(name, digest) == digest, name
            for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
                path = drive / name
                verify(path, receipt, index)
                assert base.read(path)["passed"]
                sources.append(path)
            for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl"):
                path = drive / name
                verify(path, receipt, index)
                sources.append(path)
            for name in ("BODY_COMMANDS.json", "CONTACTS.json.gz", "SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz"):
                relative = str((drive / "vehicle" / name).relative_to(ROOT))
                assert inherited.setdefault(relative, index[relative]) == index[relative]
        inputs[layout] = phases
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner, plan = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD", "INPUTS.json"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded(inputs))
    sources.extend((once, plan))
    freeze(base, record, sources, "Bind every admitted full RP-CCR segment from the supplemental tapes", frozen, inherited)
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
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console])
    binder.bound_git(base, result if result.is_file() else result.with_name("FAILURE.json"), receipt)
    data = base.read(result)
    assert set(data["layouts"]) == set(LAYOUTS)
    assert data["new_physical_steps"] == data["new_proposal_calls"] == data["new_formal_assignments"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
