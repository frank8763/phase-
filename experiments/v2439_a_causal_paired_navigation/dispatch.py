"""Freeze and run both prospective first-A candidates with exact readback."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2439_a_causal_paired_navigation"
PARENT = RUNS / "v2426_a_late_paired_observation"
SCREEN = RUNS / "v2438_a_later_causal_ray_history"
WAVE = "phase-v2439-a-causal-paired-navigation"
ARMS = ("stationary", "active")
CASE = "visible_crossing_A"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bind(base, helper, binding, indexer):
    record = base.record
    screen_receipt = helper.receipt("phase-v2438-a-later-causal-ray-history-readout")
    verdict = SCREEN / "drive/RESULT.json"
    origin = SCREEN / "SOURCE_READBACK.json"
    for path in (verdict, origin):
        binding.bound_git(base, path, screen_receipt)
    cases = [row for row in base.read(verdict)["cases"] if row["native_tick"] == 4000]
    assert [row["arm"] for row in cases] == list(ARMS)
    assert any(row["history_forecasts"]["all_frames"]["clears_original_gate"] for row in cases)
    files = dict(base.read(origin)["files"])
    assert all(binding.digest(record, ROOT / path) == digest for path, digest in files.items())
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    anchors = [origin, verdict, screen_receipt]
    for arm in ARMS:
        old = PARENT / arm
        drive = old / CASE / "PEEK/drive"
        receipt = helper.receipt(f"phase-v2426-a-late-paired-{arm}")
        indexed = indexer.indexed_members(base, receipt, token)
        retain = [old / name for name in ("CANDIDATE_TASKS.json", "PREFLIGHT.json", "REGISTERED_CERTIFICATES.json")]
        retain.extend(drive / "vehicle" / name for name in ("INITIAL_STATE.npz", "CONTACTS.json.gz", "NATIVE_TRACE.npz",
                                                           "BODY_COMMANDS.json", "SENSORS.json.gz", "SETUP.json"))
        for path in retain:
            relative = str(path.relative_to(ROOT))
            digest = indexed[relative]
            assert binding.digest(record, path) == digest, relative
            assert files.setdefault(relative, digest) == digest, relative
        for name in ("INDEPENDENT_AUDIT", "REPLAY", "TRAJECTORY_AUDIT"):
            path = drive / f"{name}.json"
            binding.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        anchors.append(receipt)
    return files, anchors


def archive_arm(base, helper, binding, arm, directory, source, state, deadline):
    record = base.record
    log = helper.invoke(base, arm, "preflight", 120)
    rehearsal = directory / "REHEARSAL_RESULT.json"
    qualified = rehearsal.is_file() and base.read(rehearsal)["passed"]
    entry = directory / "ENTRY"
    (entry / "drive").mkdir(parents=True)
    record.save(entry / "drive/RESULT.json", record.transport.encoded({
        "arm": arm, "passed": qualified, "new_physical_steps": 0,
    }))
    additional = [rehearsal] if qualified else []
    receipt = helper.publish(base, arm+"-qualification", entry, [*additional, *source, log])
    state["qualification_release"] = base.read(receipt)["release_id"]
    if not qualified or time.monotonic()+900 > deadline:
        return [receipt]
    binding.bound_git(base, rehearsal, receipt)
    admission = directory / "ADMISSION_READBACK.json"
    record.save(admission, record.transport.encoded({
        "rehearsal_sha256": binding.digest(record, rehearsal), "qualification_receipt": base.read(receipt)["release_id"],
    }))
    state["classification"] = "technical_censor"
    console = helper.invoke(base, arm, "capture", 720)
    scope = directory / CASE / "NAVIGATE"
    drive = scope / "drive"
    logs = [drive / name for name in ("ACTIVE_OBSERVATION.jsonl", "SOURCE_MANIFEST.json", "PREFIX_AUDIT.json")]
    evidence = [path for path in logs if path.is_file()]
    remote = helper.publish(base, arm+"-physical", scope, [*evidence, *source, admission, receipt, console])
    state["physical_release"] = base.read(remote)["release_id"]
    report = drive / "RESULT.json"
    if not report.is_file():
        fault = base.read(drive / "FAILURE.json")
        state["physical_native"] = fault.get("actual_native")
        return [receipt, remote]
    binding.bound_git(base, report, remote)
    result = base.read(report)
    audits = [drive / (name+".json") for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "PREFIX_AUDIT")]
    for path in audits:
        binding.bound_git(base, path, remote)
    assert all(base.read(path)["passed"] for path in audits[:3])
    last = json.loads((drive / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()[-1])
    assert result["full_stop_complete"] and result["stop_native"] == 2200
    if last["tracking_fault"] is not None:
        reason = "technical_censor"
    elif result["development_pose_arrival"]:
        reason = "arrival"
    elif result["termination"] == "CERTIFIED_A_NAVIGATION":
        reason = "other_nonarrival"
    else:
        reason = "safety_refusal"
    state.update(classification=reason, physical_native=result["actual_native"],
                 terminal_distance_m=result["goal_distance_m"], clearance_m=result["minimum_actual_clearance_m"],
                 prefix_native=base.read(audits[-1])["same_measured_prefix_native"])
    return [receipt, remote, report, *audits]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2640
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    close.verify_closed(SCREEN)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase matched A navigation development at the preregistered observation checkpoint."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    inherited, anchors = bind(base, helper, binding, indexer)
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    source.extend(EXP / name for name in ("v2437_a_causal_full_ray_history/screen.py",
        "v2421_a_active_view_capture/audit.py", "v2352_online_entry_trace_validation/screen.py",
        "v2372_b_allocator_exact_audit/audit.py"))
    source.extend(anchors)
    once = OUT / "QUEUE.once"
    state = {arm: {"classification": "unexecuted"} for arm in ARMS}
    closing = []
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for arm in ARMS:
            if time.monotonic()+1020 > deadline:
                break
            directory = OUT / arm
            directory.mkdir()
            paths = [directory / name for name in ("CANDIDATE_TASKS.json", "PREFLIGHT.json", "REGISTERED_CERTIFICATES.json")]
            for path in paths:
                record.save(path, (PARENT / arm / path.name).read_bytes())
            artifact = [*source, *paths]
            proof = directory / "SOURCE_READBACK.json"
            with base.locks():
                record.sync(artifact, f"Freeze prospective A observed navigation for the {arm} arm")
                readback = record.readback(artifact)
                hashes = dict(inherited)
                for path, digest in readback["files"].items():
                    assert hashes.setdefault(path, digest) == digest, path
                record.save(proof, record.transport.encoded({"commit": readback["commit"], "files": hashes}))
            closing.extend(archive_arm(base, helper, binding, arm, directory, [*artifact, proof], state[arm], deadline))
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(state))
    summary = OUT / "SUMMARY"
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"arms": state, "new_formal_tasks": 0}))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", OUT / "OWNED_CHILD", once, *closing])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
