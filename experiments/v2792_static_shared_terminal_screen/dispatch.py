"""Bind the terminal ledger and schedule the shared saved-root screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2790_static_shorter_entry_recovery"
PARENT_WAVE = "phase-v2790-static-shorter-entry-recovery"
QUALIFICATION = RUNS / "v2727_new_layout_native_qualification"
BANK_DIR = EXP / "v2657_staggered_rpccr_terminal_screen"
WAVE = "phase-v2792-static-shared-terminal-screen"
LAYOUTS = ("south_opening_positive_offset", "west_opening_negative_offset",
           "north_opening_positive_offset", "east_opening_negative_offset")
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BANK = load(BANK_DIR / "dispatch.py", "original_static_terminal_bank")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    bindings = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py", "v2792_wait_and_verify")
    bindings.WAIT_FOR = (PARENT.name, "v2791_static_opening_paper_readout")
    bindings.wait_for_lane()
    assert (PARENT / "QUEUE_EXIT").read_text().strip() == "0"
    verify = bindings.verify_members
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    ledger, manifest = PARENT / "SUMMARY/drive/RESULT.json", PARENT / "SOURCE_READBACK.json"
    parent_receipt = helper.receipt(PARENT_WAVE + "-summary")
    bank_receipt = helper.receipt("phase-v2657-staggered-rpccr-terminal-screen-readout")
    bank_files = [BANK_DIR / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    inherited = dict(base.read(manifest)["files"])

    def bind(receipt, paths, release_only=()):
        for name, digest in verify(base, indexer, token, receipt, paths, release_only=release_only).items():
            assert inherited.setdefault(name, digest) == digest, name

    bind(parent_receipt, [ledger, manifest])
    bind(bank_receipt, bank_files)
    assert BANK.SPEEDS == (.04, -.04, .06) and BANK.DURATIONS == (160, 320, 480, 640)
    evidence = base.read(ledger)
    assert evidence["static_development_slots"] == 16 and evidence["recovered_registry"] == "V2789"
    assert set(evidence["layouts"]) == set(LAYOUTS)
    sources = [parent_receipt, bank_receipt, ledger, manifest]
    assignments = {}
    for case in LAYOUTS:
        rows = evidence["layouts"][case]
        assert set(rows) == set(METHODS)
        for method in METHODS:
            row = rows[method]
            result = row["classification"]
            label = f"{case.split('_', 1)[0]}-{method.lower()}"
            entry = {"layout": case, "method": method, "prior": row}
            assignments[label] = entry
            if result in ("technical_censor", "unexecuted", "strict_arrival"):
                entry["screen_eligibility"] = result
                continue
            assert result in ("safety_refusal", "other_nonarrival")
            if row["terminal_distance_m"] > .50:
                entry["screen_eligibility"] = "outside_analysis_band"
                continue
            entry["screen_eligibility"] = "eligible"
            drive = PARENT / case / method.lower() / "drive"
            receipt = helper.receipt(f"{PARENT_WAVE}-{label}")
            audits = [drive / (n + ".json") for n in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
            tape = [drive / "vehicle" / n for n in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                                                   "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")]
            bind(receipt, [*audits, *tape], tape)
            assert all(base.read(path)["passed"] for path in audits)
            assert all(row[k] == v for k, v in base.read(audits[0]).items())
            assert row["bad_contacts"] == row["replay_error"] == 0 and row["stop_native"] == 2200
            assert base.read(audits[1])["replay_native"] == row["physical_steps"]
            sources.append(receipt)
    assert len(assignments) == 16
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, plan, owner, frozen = (OUT / n for n in ("QUEUE.once", "ASSIGNMENTS.json", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded(assignments))
    sources += [once, plan, *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the audited static stops to the shared original terminal arc bank", frozen, inherited)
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
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, console, owner])
    verify(base, indexer, token, receipt, [result if result.is_file() else result.with_name("FAILURE.json")])
    outcome = base.read(result)
    assert outcome["completed"] and set(outcome["entries"]) == set(assignments)
    assert outcome["new_vehicle_steps"] == outcome["new_native_queries"] == outcome["new_physical_replay_steps"] == 0
    for entry in outcome["entries"].values():
        if entry["screen_eligibility"] == "eligible" and entry["screen"]["screen_disposition"] == "completed":
            assert len(entry["screen"]["attempts"]) == 12


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
