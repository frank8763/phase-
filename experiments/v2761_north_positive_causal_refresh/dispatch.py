"""Bind the stopped tape and its certified refresh authority."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PILOT = RUNS / "v2757_certified_speed_selection_pilot"
COMPARISON = RUNS / "v2748_north_offset_dynamic_paired_transfer"
PRIOR_SCREEN = RUNS / "v2758_pilot_positive_stopped_root_screen"
ANCHOR = PILOT / "positive-rp-ccr" / "drive"
PILOT_TAG = "phase-v2757-certified-speed-selection-pilot-positive-rp-ccr"
SCREEN_TAG = "phase-v2758-pilot-positive-stopped-root-screen-readout"
WAVE = "phase-v2761-north-positive-causal-refresh"
PRECEDING = ("phase-v2759-south-certified-speed-transfer", "phase-v2760-west-certified-speed-transfer")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_limit = time.monotonic() + 54900
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in PRECEDING):
        assert time.monotonic() < wait_limit
        time.sleep(8)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(PILOT)
    closed(PRIOR_SCREEN)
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
    sources.extend([EXP / PRIOR_SCREEN.name / "run.py", EXP / "v2710_north_dynamic_moving_reference/audit.py"])

    def verify(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
        sources.append(path)
        return base.read(path)

    screen_receipt = helper.receipt(SCREEN_TAG)
    screen_index = indexer.indexed_members(base, screen_receipt, token)
    original = verify(PRIOR_SCREEN / "drive/RESULT.json", screen_receipt, screen_index)["roots"]["positive-rp-ccr"]
    source = verify(PRIOR_SCREEN / "SOURCE_READBACK.json", screen_receipt, screen_index)
    inherited = dict(source["files"])
    sources.append(screen_receipt)
    hold = original["standalone_brakes"]["periodic_history"]
    assert original["root_native"] == 6100 and original["new_proposal_calls"] == 15
    assert hold["admitted"] and hold["predicted_steps"] == 2200
    assert all(row["actor_coverage_gap_m"] <= 1e-7 and not row["eligible"] for row in original["methods"].values())

    arm_receipt = helper.receipt(PILOT_TAG)
    arm_index = indexer.indexed_members(base, arm_receipt, token)
    sources.append(arm_receipt)
    for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
        info = verify(ANCHOR / name, arm_receipt, arm_index)
        assert info["passed"]
        if name == "RESULT.json":
            assert info["classification"] == "safety_refusal" and info["physical_steps"] == 6100 and info["stop_native"] == 2200
    for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json", "CONTACTS.json.gz",
                 "scene_model.mjb"):
        relative = str((ANCHOR / "vehicle" / name).relative_to(ROOT))
        assert inherited.setdefault(relative, arm_index[relative]) == arm_index[relative]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Bind the positive stationary causal refresh and previously certified root", frozen, inherited)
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
    result, screen = (drive / name for name in ("RESULT.json", "METHOD_SCREEN.json"))
    extras = [drive / name for name in ("REFRESH_AUTHORITY.json", "METHOD_SCREEN.json", "SOURCE_MANIFEST.json") if (drive / name).is_file()]
    extras.extend(sorted(OUT.glob("*/CANDIDATES.jsonl")) + sorted(OUT.glob("*/PROPOSALS.json")))
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extras])
    for path in (result, screen, drive / "FAILURE.json", *extras):
        if path.is_file():
            binder.bound_git(base, path, receipt)
    assert result.is_file() and screen.is_file()
    assert base.read(result)["new_stationary_steps"] == 2200 and base.read(result)["new_forward_steps"] == 0
    assert base.read(screen)["new_vehicle_steps_after_refresh"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
