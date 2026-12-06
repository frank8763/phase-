"""Bind the common departure archive and one conditional MPPI continuation."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2774_west_negative_five_arm"
PRIOR_WAVE = "phase-v2774-west-negative-five-arm"
QUALIFIED = RUNS / "v2778_west_mppi_shared_wait_screen"
QUALIFIED_WAVE = "phase-v2778-west-mppi-shared-wait-screen"
PRECEDING = ("phase-v2779-south-refreshed-five-arm", "phase-v2780-west-certified-speed-continuation")
WAVE = "phase-v2781-west-mppi-shared-wait-continuation"
PHASE = "west_opening_negative_offset_negative_axis_limit"
ARMS = {"mppi": (PHASE, "MPPI")}
ROOT_TICKS = {PHASE: 7525}
ANCHORS = {PHASE: PRIOR / "rp-ccr/drive"}
ZERO = RUNS / "v2738_supplemental_dynamic_zero"
MOVING = RUNS / "v2710_north_dynamic_moving_reference"
BOUND_SCREEN = OUT / "BOUND_ROOT_SCREEN.json"
BOUND_REPLIES = OUT / "BOUND_ROOT_REPLIES.json"


class ScreenView:
    def __truediv__(self, member):
        return {"drive/METHOD_SCREEN.json": BOUND_SCREEN, "mppi/PROPOSALS.json": BOUND_REPLIES}[member]


SCREEN = ScreenView()


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    limit = time.monotonic() + 51000
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in PRECEDING):
        assert time.monotonic() < limit
        time.sleep(8)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(QUALIFIED)
    closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]

    def bind(tag, *paths):
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        for path in paths:
            proof = binder.bound_git(base, path, receipt)
            name = str(path.relative_to(ROOT))
            assert index[name] == proof["git_readback"]["files"][name], name
        sources.extend((receipt, *paths))

    archive, verdict, replies = (QUALIFIED / rel for rel in ("SOURCE_READBACK.json", "drive/RESULT.json", "drive/PROPOSALS.json"))
    bind(QUALIFIED_WAVE + "-readout", archive, verdict, replies)
    local = base.read(verdict)
    assert local["root_native"] == ROOT_TICKS[PHASE] and local["new_vehicle_steps"] == local["new_physical_replay_steps"] == 0
    assert local["classification"] is None and local["selected"]["motion_native"] == 800
    assert local["root_brake"]["admitted"] and local["root_brake"]["predicted_steps"] == 2200

    journal, native = (ANCHORS[PHASE] / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl"))
    bind(PRIOR_WAVE + "-rp-ccr", journal, native)
    with journal.open() as f:
        hold, = [row for row in map(json.loads, f) if row["kind"] == "hold" and row["native"] == ROOT_TICKS[PHASE]]
    with native.open() as f:
        matched, = [row for row in map(json.loads, f) if row["native"] == ROOT_TICKS[PHASE]]
    assert hold["proof"] == local["root_brake"] and hold["forecast"] == "periodic_history"
    ledger = PRIOR / "SUMMARY/drive/RESULT.json"
    bind(PRIOR_WAVE + "-summary", ledger)
    previous = base.read(ledger)["arms"]["mppi"]
    assert previous["classification"] == "safety_refusal" and previous["movement_native"] == 80

    inherited = dict(base.read(archive)["files"])
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    assert not (OUT / "QUEUE.once").exists()
    once, frozen, owner, plan = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD", "ASSIGNMENTS.json"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    record.save(plan, record.transport.encoded({"arms": ARMS, "common_prefix_native": ROOT_TICKS[PHASE],
                                                "original_mppi": previous, "development": True}))
    owner.touch(exist_ok=False)
    first = base.read(replies)
    assert [row["attempt"] for row in first] == list(range(local["new_mppi_queries"]))
    record.save(BOUND_REPLIES, record.transport.encoded({
        "observed_native": ROOT_TICKS[PHASE], "reused_proposal": False, "replies": [row["response"] for row in first],
    }))
    record.save(BOUND_SCREEN, record.transport.encoded({
        "root_native": ROOT_TICKS[PHASE], "observation_sha256": matched["observation_sha256"],
        "route_cursor": matched["route_index"], "standalone_brakes": {hold["forecast"]: hold["proof"]},
        "methods": {"MPPI": {"selected": local["selected"], "forecast": hold["forecast"],
                             "candidate_classification": local["classification"], "reason": local["reason"]}},
    }))
    sources.extend((once, plan, BOUND_SCREEN, BOUND_REPLIES))
    freeze(base, record, sources, "Bind the measured west post-wait prefix and original MPPI request", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "mppi", "capture", 2400)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    scope = OUT / "mppi"
    drive = scope / "drive"
    result = drive / "RESULT.json"
    extra = [p for p in (drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl",
                                                   "SOURCE_MANIFEST.json", "RECONSTRUCTED_DECISIONS.jsonl")) if p.is_file()]
    receipt = helper.publish(base, "mppi", scope, [*sources, frozen, owner, console, *extra])
    index = indexer.indexed_members(base, receipt, token)
    terminal = result if result.is_file() else drive / "FAILURE.json"
    for path in [terminal, *extra]:
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
    outcome = base.read(result)
    assert outcome["matched_prefix_native"] == ROOT_TICKS[PHASE] and outcome["stop_native"] == 2200
    assert all(base.read(drive / name)["passed"] for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"))


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
