"""Bind a single physical test to the verified forward terminal prediction."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2798_east_refreshed_five_arm"
ANCHOR = PARENT / "rp-ccr/drive"
SCREEN = RUNS / "v2802_east_dynamic_terminal_bank"
WAVE = "phase-v2803-east-dynamic-forward-correction"
START, MOTION, STOP = 17795, 320, 2200


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for path in (PARENT, SCREEN):
        closed(path)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verifier = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    original_source = SCREEN / "SOURCE_READBACK.json"
    inherited = dict(base.read(original_source)["files"])
    sources = []

    def bind(tag, paths, raw=()):
        receipt = helper.receipt(tag)
        hashes = verifier(base, indexer, token, receipt, paths, release_only=raw)
        for key, digest in hashes.items():
            assert inherited.setdefault(key, digest) == digest, key
        sources.extend((receipt, *(p for p in paths if p not in raw)))

    screen = SCREEN / "drive/RESULT.json"
    bind("phase-v2802-east-dynamic-terminal-bank-readout", [screen, original_source])
    audits = [ANCHOR / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")]
    trace = [ANCHOR / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
             "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")]
    bind("phase-v2798-east-refreshed-five-arm-rp-ccr", [*audits, *trace], trace)
    prior = base.read(audits[0])
    assert all(base.read(path)["passed"] for path in audits) and prior["physical_steps"] == START
    assert prior["classification"] == "other_nonarrival" and prior["stop_native"] == STOP
    assert prior["bad_contacts"] == prior["replay_error"] == 0 and prior["minimum_clearance_m"] >= .15
    entries = base.read(screen)["entries"]
    assert [k for k, value in entries.items() if value["eligibility"] == "eligible"] == ["rp-ccr"]
    chosen = entries["rp-ccr"]["screen"]
    selected = chosen["selected"]
    assert chosen["root_native"] == START and chosen["actor_coverage_gap_m"] == 0.
    assert selected["command"] == [.06, .06 / 1.32] and selected["motion_native"] == MOTION
    assert selected["qualified"] and selected["proof"]["predicted_steps"] == MOTION + STOP
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, owner, frozen, plan = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json", "ASSIGNMENTS.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded({"original": prior, "motion_native": MOTION, "stop_native": STOP,
                                               "selected": selected, "new_formal_assignments": 0}))
    sources.extend([once, plan, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))])
    freeze(base, record, sources, "Bind the audited east dynamic root and its single 320-step terminal correction", frozen, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    drive = OUT / "drive"
    logs = []
    try:
        logs.append(helper.invoke(base, "saved", "preflight", 300))
        check = drive / "PREFLIGHT.json"
        if check.is_file() and base.read(check)["passed"]:
            logs.append(helper.invoke(base, "east", "capture", 2000))
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = drive / "RESULT.json"
    extras = [drive / name for name in ("PREFLIGHT.json", "CORRECTION_AUTHORITY.json", "SOURCE_MANIFEST.json") if (drive / name).is_file()]
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, *logs, *extras])
    if not result.is_file():
        verifier(base, indexer, token, receipt, [drive / "FAILURE.json", *extras])
        raise RuntimeError("The single terminal continuation did not produce a verified terminal result")
    reports = [result, *(drive / name for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"))]
    verifier(base, indexer, token, receipt, [*reports, *extras])
    assert all(base.read(x)["passed"] for x in reports)
    assert base.read(result)["physical_steps"] == START + MOTION + STOP


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
