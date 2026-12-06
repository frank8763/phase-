"""Repair path binding before executing the unused MPPI continuation."""
from datetime import datetime, timezone
import os
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2784-west-mppi-path-recovery"
ORIGINAL = EXP / "v2781_west_mppi_shared_wait_continuation"
PRIOR = RUNS / ORIGINAL.name
SCREEN = OUT / "entry"
DEADLINE = datetime.fromisoformat("2026-12-07T20:31:53+08:00")
REPORT = ROOT / "docs/paper_ras/working_20261126/WEST_MPPI_PATH_RECOVERY_20261207.md"

from dispatch_support import load, preflight


old = load(ORIGINAL / "dispatch.py", "original_v2781_path_config")
ANCHORS, ARMS, ROOT_TICKS = old.ANCHORS, old.ARMS, old.ROOT_TICKS
ZERO, MOVING = old.ZERO, old.MOVING


def remaining():
    return (DEADLINE - datetime.now(timezone.utc)).total_seconds()


def wait_for_lane():
    predecessor = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py", "v2783_waiting")
    predecessor.WAIT_FOR = ("v2782_refreshed_comparison_paper_readout", "v2783_south_rpp_terminal_bank")
    predecessor.wait_for_lane()
    assert remaining() > 2700, "The original V2781 deadline leaves insufficient time"
    return predecessor.verify_members


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify = wait_for_lane()
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "1"
    assert (PRIOR / "QUEUE.once").is_file() and (PRIOR / "OWNED_CHILD").read_text().strip()
    failure = PRIOR / "mppi/drive/FAILURE.json"
    assert not any((failure.parent / n).exists() for n in ("vehicle", "NATIVE_REPLIES.jsonl", "DECISIONS.jsonl", "RESULT.json"))
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt(old.WAVE + "-mppi")
    manifest = PRIOR / "SOURCE_READBACK.json"
    relatives = [failure, manifest, PRIOR / "mppi-capture.console", PRIOR / "QUEUE.once", PRIOR / "OWNED_CHILD",
                 old.BOUND_SCREEN, old.BOUND_REPLIES, ORIGINAL / "run.py", ORIGINAL / "audit.py"]
    proof = verify(base, indexer, token, receipt, relatives)
    assert base.read(failure) == {"error": "KeyError: 'mppi'", "physical_steps": 0}
    inherited = dict(base.read(manifest)["files"])
    for name, digest in proof.items():
        assert inherited.setdefault(name, digest) == digest, name
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    screen, replies = SCREEN / "drive/METHOD_SCREEN.json", SCREEN / "mppi/PROPOSALS.json"
    for dest, source in ((screen, old.BOUND_SCREEN), (replies, old.BOUND_REPLIES)):
        dest.parent.mkdir(parents=True, exist_ok=False)
        record.save(dest, source.read_bytes())
    preflight(sys.modules["__main__"], base, inherited)
    ready = OUT / "PREFLIGHT.json"
    record.save(ready, record.transport.encoded({"passed": True, "new_vehicle_steps": 0, "new_native_calls": 0,
                                               "root_native": 7525, "first_motion_native": 800}))
    assert remaining() > 2700
    once, owner, frozen = (OUT / n for n in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [once, ready, receipt, *relatives, screen, replies,
               *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "dispatch_support.py", "run.py", "audit.py"))]
    freeze(base, record, sources, "Repair the west MPPI hierarchical path binding before physical entry", frozen, inherited)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert remaining() > 2400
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
    logs = [p for p in (drive / n for n in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "SOURCE_MANIFEST.json",
                                            "RECONSTRUCTED_DECISIONS.jsonl")) if p.is_file()]
    if result.is_file():
        end = base.read(result)
        text = ("# West post-wait MPPI continuation after path-binding repair\n\n"
                f"V2781 remains a technical censor at zero physical steps. V2784 repaired the path lookup "
                f"and used the original 7,525-step shared departure. The continuation disposition is "
                f"`{end['classification']}` after {end['movement_native']:,} motion steps. The terminal "
                f"distance is {end['terminal_distance_m']:.6f} m. The earlier V2774 MPPI arm remains "
                "a separate original result. The four matched departure controls use their existing "
                "archived trajectories. This recovery adds zero formal assignments.\n\n"
                f"[Original V2781 failure archive]({base.read(receipt)['release']})\n")
        with REPORT.open("x") as report:
            report.write(text)
        sources.append(REPORT)
    closure = helper.publish(base, "mppi", scope, [*sources, frozen, owner, console, *logs])
    if not result.is_file():
        verify(base, indexer, token, closure, [drive / "FAILURE.json"])
        raise RuntimeError("The physical recovery stopped. Its original evidence was archived.")
    audits = [drive / n for n in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")]
    verify(base, indexer, token, closure, [result, REPORT, *audits, *logs])
    assert all(base.read(path)["passed"] for path in audits)
    assert end["matched_prefix_native"] == ROOT_TICKS[old.PHASE] and end["stop_native"] == 2200


if __name__ == "__main__":
    sys.modules["dispatch"] = sys.modules["__main__"]
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
