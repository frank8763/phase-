"""Dispatch the five fixed continuations of the audited west stop."""
from datetime import datetime, timezone
import importlib.util
import json
import os
import subprocess
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
SCREEN_SCOPE = RUNS / "v2772_south_readout_west_screen"
SCREEN_WAVE = "phase-v2772-south-readout-west-screen"
AWAITED = "phase-v2773-south-positive-stationary-refresh"
REFRESH = RUNS / "v2760_west_certified_speed_transfer"
WAVE = "phase-v2774-west-negative-five-arm"
PHASE = "west_opening_negative_offset_negative_axis_limit"
METHODS = ("RP-CCR", "RP-CCR-AXIS", "RPP", "DWA", "MPPI")
ARMS = {method.lower(): (PHASE, method) for method in METHODS}
ROOT_NATIVE = 6025
ANCHORS, ROOT_TICKS = {PHASE: REFRESH / "negative-rp-ccr/drive"}, {PHASE: ROOT_NATIVE}
ZERO = RUNS / "v2738_supplemental_dynamic_zero"
MOVING = RUNS / "v2710_north_dynamic_moving_reference"
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
BOUND_SCREEN = OUT / "BOUND_ROOT_SCREEN.json"
ARCHIVED_REPLIES = SCREEN_SCOPE / "west_negative/negative-rp-ccr"


class ScreenView:
    def __truediv__(self, member):
        if member == "drive/METHOD_SCREEN.json":
            return BOUND_SCREEN
        return ARCHIVED_REPLIES / member


SCREEN = ScreenView()


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_limit = time.monotonic() + 2800
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", AWAITED]).returncode == 0:
        assert time.monotonic() < wait_limit
        time.sleep(8)
    deadline = time.monotonic() + 14800
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(SCREEN_SCOPE)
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
    receipt = helper.receipt(SCREEN_WAVE + "-readout")
    index = indexer.indexed_members(base, receipt, token)
    prior = SCREEN_SCOPE / "SOURCE_READBACK.json"
    summary = SCREEN_SCOPE / "drive/RESULT.json"
    west = SCREEN_SCOPE / "west_negative/RESULT.json"
    inputs = [prior, summary, west, *(ARCHIVED_REPLIES / label / "PROPOSALS.json" for label in ARMS)]
    for path in inputs:
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name], name

    result = base.read(summary)
    chosen = base.read(west)
    assert result["new_vehicle_steps"] == result["new_physical_replay_steps"] == 0
    assert chosen == result["roots"]["west_negative"] and chosen["root_native"] == ROOT_NATIVE
    assert chosen["eligible"] == ["MPPI"] and not chosen["technical_censors"]
    assert chosen["original"] == base.read(ANCHORS[PHASE] / "RESULT.json")
    details = chosen["screen"]
    assert details["methods"]["MPPI"]["selected"]["motion_native"] == 80
    assert all(value["admitted"] and value["predicted_steps"] == 2200 for value in details["standalone_brakes"].values())
    assert all(row["root_brake_admitted"] and row["actor_coverage_gap_m"] <= 1e-7 for row in details["methods"].values())

    inherited = dict(base.read(prior)["files"])
    for path in inputs[1:]:
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, index[name]) == index[name]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    once, frozen, owner, plan = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD", "ASSIGNMENTS.json"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    record.save(BOUND_SCREEN, record.transport.encoded(details))
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded({"arms": ARMS, "order": list(ARMS), "common_prefix_native": ROOT_NATIVE, "development": True}))
    sources = [once, plan, receipt, BOUND_SCREEN, *inputs, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    freeze(base, record, sources, "Bind the audited west stop and five continued navigation arms", frozen, inherited)

    states = {label: {"phase": phase, "method": method, "classification": "unexecuted"}
              for label, (phase, method) in ARMS.items()}
    publications = []
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for label in ARMS:
        if time.monotonic() + 2600 > deadline:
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
        logs = [drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "RECONSTRUCTED_DECISIONS.jsonl",
                                         "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        archive = helper.publish(base, label, scope, [*sources, frozen, owner, console, *logs])
        publications.append(archive)
        verified = base.read(archive)
        states[label]["release_id"] = verified["release_id"]
        if not endpoint.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, archive)
            states[label].update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (endpoint, *(drive / name for name in AUDITS)):
            binder.bound_git(base, path, archive)
        assert all(base.read(drive / name)["passed"] for name in AUDITS)
        terminal = base.read(endpoint)
        with (drive / "NATIVE_REPLIES.jsonl").open() as stream:
            reused = sum(json.loads(line)["native"] == ROOT_TICKS[PHASE] for line in stream)
        assert terminal["matched_prefix_native"] == ROOT_NATIVE and terminal["stop_native"] == 2200
        states[label].update(terminal, reused_root_replies=reused, new_live_calls=terminal["solver_calls"] - reused)
        if terminal["classification"] == "technical_censor":
            break

    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": states, "matched_prefix_native": ROOT_NATIVE, "new_formal_assignments": 0}))
    verified = helper.publish(base, "summary", summary.parent.parent, [once, plan, frozen, owner, *publications])
    published = indexer.indexed_members(base, verified, token)
    info = binder.bound_git(base, summary, verified)
    name = str(summary.relative_to(ROOT))
    assert info["git_readback"]["files"][name] == published[name]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
