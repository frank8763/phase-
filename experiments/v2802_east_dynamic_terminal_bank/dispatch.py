"""Bind the original east ledger and schedule one saved-root terminal screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2798_east_refreshed_five_arm"
PARENT_WAVE = "phase-v2798-east-refreshed-five-arm"
WAVE = "phase-v2802-east-dynamic-terminal-bank"
BANK = EXP / "v2657_staggered_rpccr_terminal_screen"
ARMS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
FORWARD_SPEEDS = (.04, .06)
DURATIONS = (160, 320, 480, 640)
STOP = 2200


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for parent in (PARENT, RUNS / "v2801_east_ledger_copyedit"):
        closed(parent)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    binder = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    old_source = PARENT / "SOURCE_READBACK.json"
    inherited = dict(base.read(old_source)["files"])
    sources = []

    def bind(tag, paths, raw=()):
        receipt = helper.receipt(tag)
        digests = binder(base, indexer, token, receipt, paths, release_only=raw)
        for key, sha in digests.items():
            assert inherited.setdefault(key, sha) == sha, key
        sources.extend((receipt, *(path for path in paths if path not in raw)))

    ledger = PARENT / "SUMMARY/drive/RESULT.json"
    bind(PARENT_WAVE + "-summary", [ledger, old_source, PARENT / "ASSIGNMENTS.json"])
    bind("phase-v2657-staggered-rpccr-terminal-screen-readout", [BANK / "PROTOCOL.md", BANK / "dispatch.py", BANK / "run.py"])
    old_bank = load(BANK / "dispatch.py", "east_terminal_preregistered_bank")
    assert tuple(v for v in old_bank.SPEEDS if v > 0) == FORWARD_SPEEDS and old_bank.DURATIONS == DURATIONS
    summary = base.read(ledger)
    assert summary["matched_prefix_native"] == 8255 and summary["new_formal_assignments"] == 0
    assert set(summary["arms"]) == set(ARMS)
    assignments = {}
    for label in ARMS:
        row = summary["arms"][label]
        status = row["classification"]
        entry = {"prior": row, "eligibility": status}
        assignments[label] = entry
        if status in ("strict_arrival", "technical_censor", "unexecuted"):
            continue
        assert status in ("other_nonarrival", "safety_refusal")
        if row["terminal_distance_m"] > .50:
            entry["eligibility"] = "outside_analysis_band"
            continue
        entry["eligibility"] = "eligible"
        drive = PARENT / label / "drive"
        audits = [drive / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")]
        tape = [drive / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")]
        bind(PARENT_WAVE + "-" + label, [*audits, *tape], tape)
        assert all(base.read(path)["passed"] for path in audits)
        assert all(row[key] == value for key, value in base.read(audits[0]).items())
        assert row["stop_native"] == STOP and row["bad_contacts"] == row["replay_error"] == 0
        assert base.read(audits[1])["replay_native"] == row["physical_steps"]

    for name, sha in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == sha, name
    plan, once, owner, frozen = (OUT / name for name in ("ASSIGNMENTS.json", "QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded(assignments))
    sources += [plan, once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the audited east dynamic stops and original forward terminal bank", frozen, inherited)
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
    binder(base, indexer, token, receipt, [result if result.exists() else result.with_name("FAILURE.json")])
    outcome = base.read(result)
    assert outcome["completed"] and set(outcome["entries"]) == set(assignments)
    assert all(outcome[key] == 0 for key in ("new_vehicle_steps", "new_native_queries", "new_physical_replay_steps", "new_formal_assignments"))
    for entry in outcome["entries"].values():
        saved = entry.get("screen")
        if saved is not None and saved["screen_disposition"] == "completed":
            assert len(saved["attempts"]) == len(FORWARD_SPEEDS) * len(DURATIONS)
            assert saved["actor_coverage_gap_m"] <= 1e-7


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
