"""Bind the original east stopped authority and execute one refresh."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2734_east_dynamic_paired_transfer"
ANCHOR = PARENT / "positive-rp-ccr/drive"
PRIOR_SCREEN = RUNS / "v2743_east_stopped_root_import_recovery"
START, STOP = 6055, 2200
WAVE = "phase-v2796-east-dynamic-stationary-refresh"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARENT, PRIOR_SCREEN, RUNS / "v2795_east_static_correction_paper"):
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
    prior_manifest = PRIOR_SCREEN / "SOURCE_READBACK.json"
    stopped = PRIOR_SCREEN / "drive/RESULT.json"
    inherited = dict(base.read(prior_manifest)["files"])
    sources = []

    def bind(tag, paths, release_only=()):
        receipt = helper.receipt(tag)
        for name, digest in verify(base, indexer, token, receipt, paths, release_only=release_only).items():
            assert inherited.setdefault(name, digest) == digest, name
        sources.extend((receipt, *(path for path in paths if path not in release_only)))

    bind("phase-v2743-east-stopped-root-import-recovery-readout", [prior_manifest, stopped])
    bind("phase-v2734-east-dynamic-paired-transfer-summary", [PARENT / "SUMMARY/drive/RESULT.json"])
    reports = [ANCHOR / (n + ".json") for n in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT")]
    tape = [ANCHOR / "vehicle" / n for n in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                                           "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")]
    bind("phase-v2734-east-dynamic-paired-transfer-positive-rp-ccr", [*reports, *tape], tape)
    stationary = EXP / "v2761_north_positive_causal_refresh"
    bind("phase-v2761-north-positive-causal-refresh-readout", [stationary / n for n in ("dispatch.py", "run.py", "audit.py")])
    endpoint = EXP / "v2758_pilot_positive_stopped_root_screen"
    bind("phase-v2758-pilot-positive-stopped-root-screen-readout", [endpoint / n for n in ("dispatch.py", "run.py")])

    origin = base.read(reports[0])
    assert all(base.read(path)["passed"] for path in reports)
    assert origin["phase"] == "east_opening_negative_offset_positive_axis_limit" and origin["physical_steps"] == START
    assert origin["stop_native"] == STOP and origin["minimum_clearance_m"] >= .15 and origin["bad_contacts"] == origin["replay_error"] == 0
    old = base.read(stopped)["roots"]
    positive, negative = (old[label] for label in ("positive-rp-ccr", "negative-rp-ccr"))
    assert positive["root_native"] == START and negative["root_native"] == 6090
    assert all(proof["admitted"] and proof["predicted_steps"] == STOP for proof in positive["standalone_brakes"].values())
    assert all(not proof["admitted"] for proof in negative["standalone_brakes"].values())
    assert [method for method, row in positive["methods"].items() if row["eligible"]] == ["MPPI"]
    assert not any(row["eligible"] for row in negative["methods"].values())
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    once, owner, frozen, plan = (OUT / n for n in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json", "ASSIGNMENTS.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded({"positive_root_native": START, "new_stationary_steps": STOP,
                                               "negative_root_native": 6090, "negative_disposition": "standalone_brake_refused",
                                               "new_formal_assignments": 0}))
    sources += [once, plan, *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    freeze(base, record, sources, "Bind the audited east positive stop for its single stationary refresh", frozen, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "stationary", "capture", 1800)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    drive = OUT / "drive"
    result = drive / "RESULT.json"
    extras = [p for p in (drive / n for n in ("REFRESH_AUTHORITY.json", "SOURCE_MANIFEST.json", "METHOD_SCREEN.json")) if p.is_file()]
    extras += sorted(OUT.glob("*/PROPOSALS.json")) + sorted(OUT.glob("*/CANDIDATES.jsonl"))
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extras])
    if (drive / "FAILURE.json").is_file():
        verify(base, indexer, token, receipt, [drive / "FAILURE.json"])
        raise RuntimeError("The single east refresh qualification terminated and its evidence is archived")
    reports = [result, *(drive / (n + ".json") for n in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"))]
    verify(base, indexer, token, receipt, [*reports, *extras])
    assert all(base.read(path)["passed"] for path in reports)
    physical = base.read(result)
    assert physical["physical_steps"] == START + STOP and physical["new_stationary_steps"] == STOP and physical["new_forward_steps"] == 0
    root = base.read(drive / "METHOD_SCREEN.json")["root"]
    assert root["root_native"] == START + STOP and set(root["methods"]) == {"RP-CCR", "RP-CCR-AXIS", "RPP", "DWA", "MPPI"}


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
