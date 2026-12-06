"""Bind the two verified refresh receipts and run five matched arms."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2798-east-refreshed-five-arm"
REFRESH = RUNS / "v2796_east_dynamic_stationary_refresh"
ENTRY = RUNS / "v2797_east_refreshed_native_screen"
PHASE = "east_opening_negative_offset_positive_axis_limit"
METHODS = ("RP-CCR", "RP-CCR-AXIS", "RPP", "DWA", "MPPI")
ROOT_NATIVE = 8255
ARMS = {method.lower(): (PHASE, method) for method in METHODS}
ANCHORS, ROOT_TICKS = {PHASE: REFRESH / "drive"}, {PHASE: ROOT_NATIVE}
ZERO = RUNS / "v2731_new_layout_dynamic_zero"
MOVING = RUNS / "v2710_north_dynamic_moving_reference"
SCREEN = OUT / "entry"
BINDER_RUN = EXP / "v2766_refreshed_north_five_arm/run.py"
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 17340
    bindings = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py", "east_pair_readback_helpers")
    bindings.WAIT_FOR = (REFRESH.name, ENTRY.name)
    bindings.wait_for_lane()
    assert (ENTRY / "QUEUE_EXIT").read_text().strip() == "0" and (REFRESH / "QUEUE_EXIT").read_text().strip() == "1"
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
    refresh_receipt = helper.receipt("phase-v2796-east-dynamic-stationary-refresh-readout")
    entry_receipt = helper.receipt("phase-v2797-east-refreshed-native-screen-readout")
    manifest, result = ENTRY / "SOURCE_READBACK.json", ENTRY / "drive/RESULT.json"
    inherited = dict(base.read(manifest)["files"])
    reports = [ANCHORS[PHASE] / name for name in ("RESULT.json", *AUDITS)]
    tape = [ANCHORS[PHASE] / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                                                         "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")]
    replies = [ENTRY / "drive" / label / "PROPOSALS.json" for label in ARMS]
    for receipt, paths, raw in ((refresh_receipt, [*reports, *tape], tape), (entry_receipt, [manifest, result, *replies], ())):
        for name, digest in verify(base, indexer, token, receipt, paths, release_only=raw).items():
            assert inherited.setdefault(name, digest) == digest, name
    assert all(base.read(path)["passed"] for path in reports)
    physical = base.read(reports[0])
    assert physical["phase"] == PHASE and physical["physical_steps"] == ROOT_NATIVE and physical["stop_native"] == 2200
    screen_result = base.read(result)
    assert screen_result["new_vehicle_steps"] == screen_result["new_physical_replay_steps"] == 0
    root = screen_result["root"]
    assert root["root_native"] == ROOT_NATIVE and set(root["methods"]) == set(METHODS)
    assert all(row["root_brake_admitted"] and row["actor_coverage_gap_m"] <= 1e-7 for row in root["methods"].values())
    assert {name for name, row in root["methods"].items() if row["eligible"]} == set(METHODS) - {"RP-CCR-AXIS"}
    assert root["methods"]["RP-CCR-AXIS"]["candidate_classification"] == "safety_refusal"
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    flat = SCREEN / "drive/METHOD_SCREEN.json"
    flat.parent.mkdir(parents=True)
    record.save(flat, record.transport.encoded(root))
    bound = []
    for (label, (_, method)), path in zip(ARMS.items(), replies, strict=True):
        proposal = base.read(path)
        reused = method == "RP-CCR-AXIS"
        assert proposal["observed_native"] == ROOT_NATIVE and proposal["reused_proposal"] == reused
        assert len(proposal["replies"]) == root["methods"][method]["new_queries"] + int(reused)
        dest = SCREEN / label / "PROPOSALS.json"
        dest.parent.mkdir()
        record.save(dest, path.read_bytes())
        bound.append(dest)
    assert base.read(bound[0])["replies"] == base.read(bound[1])["replies"]
    once, frozen, owner, plan = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD", "ASSIGNMENTS.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded({"arms": ARMS, "order": list(ARMS), "common_prefix_native": ROOT_NATIVE,
                                                "new_formal_assignments": 0}))
    sources = [once, plan, flat, *bound, manifest, result, refresh_receipt, entry_receipt, *reports, *replies, BINDER_RUN,
               *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    freeze(base, record, sources, "Bind the east refreshed root and all five matched continuation assignments", frozen, inherited)

    states = {label: {"phase": phase, "method": method, "classification": "unexecuted"}
              for label, (phase, method) in ARMS.items()}
    publications = []
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for label in ARMS:
        if time.monotonic() + 2800 > deadline:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        endpoint = drive / "RESULT.json"
        logs = [p for p in (drive / n for n in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "RECONSTRUCTED_DECISIONS.jsonl",
                                               "SOURCE_MANIFEST.json")) if p.is_file()]
        receipt = helper.publish(base, label, scope, [*sources, frozen, owner, console, *logs])
        publications.append(receipt)
        states[label]["release_id"] = base.read(receipt)["release_id"]
        if not endpoint.is_file():
            failure = drive / "FAILURE.json"
            verify(base, indexer, token, receipt, [failure])
            states[label].update(classification="technical_censor", failure=base.read(failure))
            break
        checks = [drive / name for name in AUDITS]
        verify(base, indexer, token, receipt, [endpoint, *checks])
        assert all(base.read(path)["passed"] for path in checks)
        terminal = base.read(endpoint)
        assert terminal["matched_prefix_native"] == ROOT_NATIVE and terminal["stop_native"] == 2200
        with (drive / "NATIVE_REPLIES.jsonl").open() as stream:
            reused = sum(json.loads(line)["native"] == ROOT_NATIVE for line in stream)
        states[label].update(terminal, reused_root_replies=reused, new_live_calls=terminal["solver_calls"] - reused)
        if terminal["classification"] == "technical_censor":
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": states, "matched_prefix_native": ROOT_NATIVE,
                                                   "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [*sources, frozen, owner, *publications])
    verify(base, indexer, token, receipt, [summary])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
