"""Verify the shared screen and dispatch its single qualified east correction."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2790_static_shorter_entry_recovery"
PARENT_SCREEN = RUNS / "v2792_static_shared_terminal_screen"
QUALIFICATION = RUNS / "v2727_new_layout_native_qualification"
CASE = "east_opening_negative_offset"
ANCHOR = PARENT / CASE / "rp-ccr/drive"
SCREEN = PARENT_SCREEN / "drive/RESULT.json"
WAVE = "phase-v2793-east-static-forward-correction"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARENT, PARENT_SCREEN):
        closed(scope)
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    screen_receipt = helper.receipt("phase-v2792-static-shared-terminal-screen-readout")
    arm_receipt = helper.receipt("phase-v2790-static-shorter-entry-recovery-east-rp-ccr")
    manifest = PARENT_SCREEN / "SOURCE_READBACK.json"
    inherited = dict(base.read(manifest)["files"])

    def bind(receipt, paths, release_only=()):
        for name, digest in verify(base, indexer, token, receipt, paths, release_only=release_only).items():
            assert inherited.setdefault(name, digest) == digest, name

    bind(screen_receipt, [SCREEN, manifest])
    prefix = [ANCHOR / (name + ".json") for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    journals = [ANCHOR / n for n in ("SIGNED_BLOCKS.jsonl", "NATIVE_REPLIES.jsonl")]
    tape = [ANCHOR / "vehicle" / n for n in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                                           "SENSORS.json.gz", "CONTACTS.json.gz", "BODY_COMMANDS.json")]
    bind(arm_receipt, [*prefix, *journals, *tape], tape)
    assert all(base.read(path)["passed"] for path in prefix)
    evidence = base.read(SCREEN)
    assert evidence["completed"] and evidence["new_vehicle_steps"] == 0
    entries = evidence["entries"]
    root = entries["east-rp-ccr"]["screen"]
    choice = root["selected_forward"]
    assert base.read(prefix[0])["classification"] == "other_nonarrival" and root["root_native"] == 11240
    assert root["standalone_brake"]["admitted"] and choice["duration_native"] == 160 and choice["qualified"]
    assert choice["gear"] == 1 and choice["command"][0] == .06 and choice["proof"]["admitted"]
    assert entries["east-rpp"]["screen"]["selected_forward"] is None
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, owner, frozen = (OUT / n for n in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [once, SCREEN, screen_receipt, arm_receipt, manifest, *prefix, *journals,
               *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    freeze(base, record, sources, "Bind the east static stop and the original 160-step forward correction", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "east-rp-ccr", "capture", 2400)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    drive = OUT / "drive"
    result = drive / "RESULT.json"
    extras = [p for p in (drive / n for n in ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl",
                                             "CAUSAL_AUDIT.json", "SOURCE_MANIFEST.json")) if p.is_file()]
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extras])
    if not result.is_file():
        verify(base, indexer, token, receipt, [drive / "FAILURE.json"])
        raise RuntimeError("The conditional physical arm was censored and archived")
    audits = [drive / (n + ".json") for n in ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    verify(base, indexer, token, receipt, [result, *audits])
    assert all(base.read(path)["passed"] for path in audits)
    outcome = base.read(result)
    assert outcome["matched_prefix_native"] == 11240 and outcome["physical_steps"] == 13600
    assert outcome["new_motion_native"] == 160 and outcome["new_stop_native"] == 2200 and outcome["new_native_queries"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
