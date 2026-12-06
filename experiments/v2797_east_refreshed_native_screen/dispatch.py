"""Use the frozen east refreshed endpoint and only its unused frontend allowance."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2796_east_dynamic_stationary_refresh"
WAVE = "phase-v2797-east-refreshed-native-screen"
DEADLINE = datetime.fromisoformat("2026-12-07T07:55:16+08:00")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    helper_binding = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py", "sealed_east_screen_readback")
    helper_binding.WAIT_FOR = (PRIOR.name,)
    helper_binding.wait_for_lane()
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "1"
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt("phase-v2796-east-dynamic-stationary-refresh-readout")
    drive = PRIOR / "drive"
    reports = [drive / (n + ".json") for n in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT")]
    failure, manifest, prior_console = drive / "FAILURE.json", PRIOR / "SOURCE_READBACK.json", PRIOR / "stationary-capture.console"
    evidence = [failure, manifest, prior_console, drive / "REFRESH_AUTHORITY.json", *reports]
    tape = [drive / "vehicle" / n for n in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                                           "CONTACTS.json.gz", "SENSORS.json.gz")]
    inherited = dict(base.read(manifest)["files"])
    for name, digest in helper_binding.verify_members(base, indexer, token, receipt, [*evidence, *tape], release_only=tape).items():
        assert inherited.setdefault(name, digest) == digest, name
    assert all(base.read(path)["passed"] for path in reports)
    assert base.read(reports[0])["physical_steps"] == base.read(failure)["physical_steps"] == 8255
    assert base.read(reports[3])["new_lidar_packets"] == 440 and base.read(reports[3])["maximum_actor_coverage_gap_m"] == 0.
    assert "Filesystem mutation outside isolated experiment" in base.read(failure)["error"]
    assert "rp-ccr" in base.read(failure)["error"] and not (drive / "METHOD_SCREEN.json").exists()
    assert not list(PRIOR.glob("*/PROPOSALS.json")) and not list(PRIOR.glob("*/solver"))
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, owner, frozen = (OUT / n for n in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [once, receipt, PRIOR / "QUEUE_EXIT", *evidence,
               *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the audited east refreshed root and unread native proposal allowance", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert (DEADLINE - datetime.now(timezone.utc)).total_seconds() > 1050
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    extras = sorted((OUT / "drive").glob("*/PROPOSALS.json")) + sorted((OUT / "drive").glob("*/CANDIDATES.jsonl"))
    closure = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extras])
    terminal = result if result.is_file() else result.with_name("FAILURE.json")
    helper_binding.verify_members(base, indexer, token, closure, [terminal, *extras])
    row = base.read(result)
    assert row["new_vehicle_steps"] == row["new_physical_replay_steps"] == 0
    assert row["root"]["root_native"] == 8255


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
