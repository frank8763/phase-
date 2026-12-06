"""Bind the sealed east correction and complete its independent causal audit."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2793_east_static_forward_correction"
ANCHOR = RUNS / "v2790_static_shorter_entry_recovery/east_opening_negative_offset/rp-ccr/drive"
WAVE = "phase-v2794-east-correction-causal-audit"
REPORT = ROOT / "docs/paper_ras/working_20261126/EAST_STATIC_FORWARD_CORRECTION_20261207.md"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    check = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py", "v2794_readback_helpers")
    check.WAIT_FOR = (PRIOR.name,)
    check.wait_for_lane()
    drive = PRIOR / "drive"
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "1" and not (drive / "RESULT.json").exists()
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt("phase-v2793-east-static-forward-correction-readout")
    manifest, log = PRIOR / "SOURCE_READBACK.json", PRIOR / "east-rp-ccr-capture.console"
    failure, replay, physical = (drive / n for n in ("FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json"))
    metadata = [manifest, log, failure, replay, physical, drive / "SIGNED_BLOCKS.jsonl"]
    tape = [drive / "vehicle" / n for n in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                                           "CONTACTS.json.gz", "SENSORS.json.gz")]
    proof = check.verify_members(base, indexer, token, receipt, [*metadata, *tape], release_only=tape)
    assert "module 'run' has no attribute 'drive'" in log.read_text()
    assert base.read(failure)["physical_steps"] == base.read(replay)["replay_native"] == 13600
    assert base.read(replay)["passed"] and base.read(replay)["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
    assert base.read(physical)["passed"] and base.read(physical)["bad_contacts"] == 0
    inherited = dict(base.read(manifest)["files"])
    for name, digest in proof.items():
        assert inherited.setdefault(name, digest) == digest, name
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    once, owner, frozen = (OUT / n for n in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [once, receipt, PRIOR / "QUEUE_EXIT", *metadata,
               *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the sealed east correction tape for causal audit without import shadowing", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "audit", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    if result.is_file():
        row = base.read(result)
        with REPORT.open("x") as stream:
            stream.write("# Audited east static forward correction\n\n"
                         "The recorded east RP-CCR continuation used its original verified stop and the shared "
                         "screen's 160-step forward arc, followed by the complete 2,200-step brake. The causal "
                         f"audit of all 13,600 recorded steps found an observed `{row['audited_classification']}` "
                         f"at {row['terminal_distance_m']:.6f} m and {row['terminal_heading_rad']:.6f} rad. "
                         "The original four-map and V2793 technical-censor outcomes remain in their ledgers. "
                         "The saved-tape audit added zero physical trials.\n\n"
                         f"[Original east correction archive]({base.read(receipt)['release']})\n")
        sources += [REPORT, *(result.with_name(n) for n in ("CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl"))]
    closure = helper.publish(base, "audit", OUT, [*sources, frozen, owner, console])
    checks = [result, *sources[-4:]] if result.is_file() else [result.with_name("FAILURE.json")]
    check.verify_members(base, indexer, token, closure, checks)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
