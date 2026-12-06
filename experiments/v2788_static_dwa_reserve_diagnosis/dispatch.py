"""Bind the censored static DWA tape and diagnose reserve without new motion."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2787_registered_static_opening_pairs"
CASE = "south_opening_positive_offset"
DRIVE = PRIOR / CASE / "dwa/drive"
WAVE = "phase-v2788-static-dwa-reserve-diagnosis"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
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
    receipt = helper.receipt("phase-v2787-registered-static-opening-pairs-south-dwa")
    ledger_receipt = helper.receipt("phase-v2787-registered-static-opening-pairs-summary")
    summary = PRIOR / "SUMMARY/drive/RESULT.json"
    verify(base, indexer, token, ledger_receipt, [summary])
    assert base.read(summary)["layouts"][CASE]["DWA"]["classification"] == "technical_censor"
    manifest = PRIOR / "SOURCE_READBACK.json"
    console = PRIOR / "south-dwa-capture.console"
    evidence = [manifest, console, *(DRIVE / n for n in ("FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                                                         "SIGNED_BLOCKS.jsonl", "NATIVE_REPLIES.jsonl"))]
    tape = [DRIVE / "vehicle" / n for n in ("NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SETUP.json",
                                           "CONTACTS.json.gz", "SENSORS.json.gz", "BODY_COMMANDS.json")]
    inherited = dict(base.read(manifest)["files"])
    for name, digest in verify(base, indexer, token, receipt, [*evidence, *tape], release_only=tape).items():
        assert inherited.setdefault(name, digest) == digest, name
    assert "(10200, 12300, -0.0006613942466199563)" in console.read_text()
    replay = base.read(DRIVE / "REPLAY.json")
    physics = base.read(DRIVE / "INDEPENDENT_AUDIT.json")
    assert replay["passed"] and replay["replay_native"] == 14585 and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0
    assert physics["passed"] and physics["bad_contacts"] == 0
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, owner, frozen = (OUT / n for n in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [once, receipt, summary, ledger_receipt, *evidence, *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the static DWA reserve witness and original duration bank", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        journal = helper.invoke(base, "saved", "diagnose", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    rebuilt = result.with_name("RECONSTRUCTED_SIGNED_BLOCKS.jsonl")
    closure = helper.publish(base, "readout", OUT, [*sources, frozen, journal, owner, *([rebuilt] if rebuilt.is_file() else [])])
    verify(base, indexer, token, closure, [result, rebuilt] if result.is_file() else [result.with_name("FAILURE.json")])
    assert result.is_file() and base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
