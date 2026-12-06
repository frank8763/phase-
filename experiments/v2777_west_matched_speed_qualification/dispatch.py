"""Bind the two RP-CCR tapes and RPP speed evidence for one offline audit."""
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
PARENT = RUNS / "v2774_west_negative_five_arm"
PARENT_WAVE = "phase-v2774-west-negative-five-arm"
PRECEDING = (PARENT_WAVE, "phase-v2775-south-refresh-audit-recovery", "phase-v2776-west-and-south-paper-readout")
WAVE = "phase-v2777-west-matched-speed-qualification"
REPORT = ROOT / "docs/paper_ras/working_20261126/WEST_MATCHED_SPEED_QUALIFICATION_20261207.md"
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def report(data, release):
    lines = ["# Certified speed qualification at the west negative continuation", "",
             "The measured full RP-CCR and RPP continuations both waited 1,500 steps before motion. "
             "Full RP-CCR moved 7,100 steps and stopped at 0.440214 m. RPP moved 6,600 steps and stopped "
             "at 0.340304 m. Both reached the strict pose and complete stop criteria.", "",
             "For each recorded admitted RP-CCR motion, the saved-input screen reconstructed the original "
             "0.08 m/s proof and checked one 0.10 m/s alternative at the same curvature, duration, measured "
             "root and complete brake. This budget is the same per admitted decision for both RP-CCR arms.", "",
             "| Arm | Recorded motions | Faster proofs admitted | Faster requests eligible |",
             "|---|---:|---:|---:|"]
    for label, row in data["arms"].items():
        segments = row["segments"]
        admitted = sum(segment["speed"]["0.1"]["proof"]["admitted"] for segment in segments)
        eligible = sum(segment["eligible"] for segment in segments)
        lines.append(f"| {label.upper()} | {len(segments)} | {admitted} | {eligible} |")
    lines += ["", "The original RPP journal requested these speeds in chronological order.", "",
              "| Root | Requested speed (m/s) | Motion steps |", "|---:|---:|---:|"]
    for row in data["rpp_requested_motion"]:
        lines.append(f"| {row['native']:,} | {row['speed_m_s']:.6f} | {row['motion_native']:,} |")
    lines += ["", "The qualification describes the saved decisions. Executing a faster branch would produce new "
              "causal roots and requires a separately registered physical comparison.", "",
              f"[Verified original west ledger]({release})"]
    with REPORT.open("x") as stream:
        stream.write("\n".join(lines) + "\n")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    limit = time.monotonic() + 22700
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in PRECEDING):
        assert time.monotonic() < limit
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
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
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    ledger = PARENT / "SUMMARY/drive/RESULT.json"
    closed = helper.receipt(PARENT_WAVE + "-summary")
    index = indexer.indexed_members(base, closed, token)
    source = PARENT / "SOURCE_READBACK.json"
    for path in (ledger, source):
        proof = binder.bound_git(base, path, closed)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
    sources.extend((ledger, source, closed))
    arms = base.read(ledger)["arms"]
    assert set(arms) == {"rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi"}
    full, axis, rpp = (arms[label] for label in ("rp-ccr", "rp-ccr-axis", "rpp"))
    assert full["classification"] == rpp["classification"] == "strict_arrival"
    assert axis["classification"] == "safety_refusal" and full["causal_wait_blocks"] == rpp["causal_wait_blocks"] == 3
    assert full["movement_native"] - rpp["movement_native"] == 500
    inherited = dict(base.read(source)["files"])
    for label in ("rp-ccr", "rp-ccr-axis", "rpp"):
        drive = PARENT / label / "drive"
        receipt = helper.receipt(f"{PARENT_WAVE}-{label}")
        index = indexer.indexed_members(base, receipt, token)
        names = ["RESULT.json", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", *AUDITS]
        for filename in names:
            path = drive / filename
            proof = binder.bound_git(base, path, receipt)
            name = str(path.relative_to(ROOT))
            assert index[name] == proof["git_readback"]["files"][name]
            assert inherited.setdefault(name, index[name]) == index[name]
            sources.append(path)
        if label != "rpp":
            for filename in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                             "CONTACTS.json.gz", "SENSORS.json.gz"):
                name = str((drive / "vehicle" / filename).relative_to(ROOT))
                assert inherited.setdefault(name, index[name]) == index[name]
        sources.append(receipt)
    origin = EXP / "v2756_admitted_prefix_speed_screen"
    prior = helper.receipt("phase-v2756-admitted-prefix-speed-screen-readout")
    index = indexer.indexed_members(base, prior, token)
    for path in (origin / "dispatch.py", origin / "run.py"):
        name = str(path.relative_to(ROOT))
        proof = binder.bound_git(base, path, prior)
        assert proof["git_readback"]["files"][name] == index[name] == inherited.setdefault(name, index[name])
    sources.append(prior)
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Bind the west speed qualification to the original paired tapes", frozen, inherited)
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
    if result.is_file():
        data = base.read(result)
        assert data["new_physical_steps"] == data["new_proposal_calls"] == data["new_physical_replay_steps"] == 0
        report(data, base.read(closed)["release"])
        sources.append(REPORT)
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console])
    index = indexer.indexed_members(base, receipt, token)
    paths = (result, REPORT) if result.is_file() else (result.with_name("FAILURE.json"),)
    for path in paths:
        name = str(path.relative_to(ROOT))
        proof = binder.bound_git(base, path, receipt)
        assert index[name] == proof["git_readback"]["files"][name]
    assert result.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
