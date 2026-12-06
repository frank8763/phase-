"""Run the frozen two-checkpoint A1 rule on the new phase and seed."""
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
OUT = RUNS / "v2506_a_held_noise_seed_transfer"
PARENT = RUNS / "v2439_a_causal_paired_navigation"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
WAVE = "phase-v2506-a-held-noise-seed-transfer"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git_scope(base, record, sources, message, output, inherited=()):
    with base.locks():
        record.sync(sources, message)
        proof = record.readback(sources)
        proof["files"] = {**dict(inherited), **proof["files"]}
        record.save(output, record.transport.encoded(proof))


def arm_result(base, binding, helper, scope, arm, source, state, deadline):
    if time.monotonic()+900 > deadline:
        state["reason"] = "insufficient_remaining_window"
        return None
    log = helper.invoke(base, arm, "capture", 720)
    drive = scope / "drive"
    evidence = [drive / name for name in ("ACTIVE_OBSERVATION.jsonl", "PAIR_ENTRY_AUDIT.json", "SOURCE_MANIFEST.json")]
    receipt = helper.publish(base, arm+"-physical", scope, [*source, log, *(file for file in evidence if file.is_file())])
    state["release"] = base.read(receipt)["release_id"]
    report = drive / "RESULT.json"
    if not report.is_file():
        failure = base.read(drive / "FAILURE.json")
        state.update(classification="technical_censor", physical_native=failure.get("actual_native"))
        return receipt
    binding.bound_git(base, report, receipt)
    value = base.read(report)
    for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "PAIR_ENTRY_AUDIT"):
        file = drive / (name+".json")
        binding.bound_git(base, file, receipt)
        assert base.read(file)["passed"]
    assert value["full_stop_complete"] and value["stop_native"] == 2200
    last = json.loads((drive / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()[-1])
    ending = value["termination"]
    if last["tracking_fault"] is not None:
        label = "technical_censor"
    elif value["development_pose_arrival"]:
        label = "arrival"
    elif ending == "CERTIFIED_A_NAVIGATION":
        label = "other_nonarrival"
    else:
        label = "safety_refusal"
    state.update(classification=label, physical_native=value["actual_native"],
                 terminal_distance_m=value["goal_distance_m"], clearance_m=value["minimum_actual_clearance_m"],
                 last_causal_action=last["action"], last_decision_native=last["native"], termination=ending)
    return receipt


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2640
    geometry = RUNS / "v2445_a_observed_paths_phase_transfer"
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    verify_closed(geometry)
    verify_closed(RUNS / "v2448_phase_transfer_earlier_pair")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase A1 fixed +1 s phase at a distinct held lidar seed with two original checkpoints."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    witness = geometry / "drive/RESULT.json"
    origin_receipt = helper.receipt("phase-v2445-a-observed-paths-phase-transfer-readout")
    binding.bound_git(base, witness, origin_receipt)
    screen = base.read(witness)["cases"][0]
    assert screen["archive"].startswith("runs/v2439_")
    cell = next(row for row in screen["shifted_geometry"] if row["phase_offset_s"] == 0)
    assert cell["sampled_above_predictive_floor"]
    original = RUNS / "v2356_crossing_a_visible_reference/TASKS.json"
    old_receipt = helper.receipt("phase-v2356-crossing-a-visible-reference")
    binding.bound_git(base, original, old_receipt)
    definition = dict(base.read(original)["tasks"][CASE])
    w = definition["actor"]["omega_rad_s"]
    phase_lipschitz_bound = cell["sampled_clearance_m"] - w*definition["actor"]["amplitude_m"]
    assert phase_lipschitz_bound >= .24353421020226934
    definition["phase"] += w
    definition["seed"] = 10060108
    definition["nominal_clearance_lower_m"] = min(definition["nominal_clearance_lower_m"], phase_lipschitz_bound)
    tasks = OUT / "TASKS.json"
    record.save(tasks, record.transport.encoded({"tasks": {CASE: definition}}))
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "continuation.py", "audit.py", "dispatch.py")]
    source += [tasks, once, original, old_receipt, witness, origin_receipt]
    prior = RUNS / "v2505_commitment_observation_histories/drive/RESULT.json"
    prior_receipt = helper.receipt("phase-v2505-commitment-observation-histories-readout")
    binding.bound_git(base, prior, prior_receipt)
    assert base.read(prior)["early_comparison_complete"]
    source.extend((prior, prior_receipt))
    source += [EXP / name for name in ("v2439_a_causal_paired_navigation/run.py",
        "v2421_a_active_view_capture/audit.py", "v2437_a_causal_full_ray_history/screen.py",
        "v2352_online_entry_trace_validation/screen.py", "v2299_visible_crossing_reference/scene.py")]
    frozen = OUT / "SOURCE_READBACK.json"
    git_scope(base, record, source, "Freeze two causal checkpoints for A1 +1 second and seed 10060108", frozen)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    state = {arm: {"classification": "unexecuted", "physical_native": 0} for arm in ARMS}
    closures = []
    try:
        log = helper.invoke(base, "entry", "measure", 120)
        scope = OUT / CASE / "REFERENCE"
        drive = scope / "drive"
        receipt = helper.publish(base, "measurement", scope, [*source, frozen, log])
        closures.append(receipt)
        report = drive / "RESULT.json"
        if report.is_file():
            binding.bound_git(base, report, receipt)
            result = base.read(report)
            assert result["new_physical_steps"] == 0 and result["acquired_actual_native_zero_packet"]
            token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
            archive = indexer.indexed_members(base, receipt, token)
            raw = {}
            for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
                file = drive / "vehicle" / name
                relative = str(file.relative_to(ROOT))
                expected = archive[relative]
                assert binding.digest(record, file) == expected, relative
                raw[relative] = expected
            for arm in ARMS:
                certificate = result["initial_certificates"].get("0" if arm == "stationary" else "250")
                if not certificate or not certificate["admitted"]:
                    state[arm]["reason"] = "initial_causal_certificate_unavailable_or_refused"
                    continue
                arm_dir = OUT / arm
                arm_dir.mkdir()
                prereg = arm_dir / "REGISTERED_CERTIFICATES.json"
                preflight = arm_dir / "PREFLIGHT.json"
                candidate = arm_dir / "CANDIDATE_TASKS.json"
                record.save(prereg, record.transport.encoded({"initial": certificate}))
                record.save(preflight, record.transport.encoded({"passed": True,
                    "actual_reference_first_packet_sha256": result["actual_reference_first_packet_sha256"]}))
                record.save(candidate, record.transport.encoded({"tasks": {"visible_crossing_B": definition}}))
                arm_proof = arm_dir / "SOURCE_READBACK.json"
                extras = [*source, frozen, report, receipt, prereg, preflight, candidate]
                git_scope(base, record, extras, f"Bind fresh A1 transfer evidence for {arm}", arm_proof, raw)
                admission = arm_dir / "ADMISSION_READBACK.json"
                record.save(admission, arm_proof.read_bytes())
                finished = arm_result(base, binding, helper, arm_dir / CASE / "NAVIGATE", arm,
                                      [*extras, arm_proof, admission], state[arm], deadline)
                if finished:
                    closures.append(finished)
        else:
            for item in state.values():
                item["reason"] = "no_terminal_measurement_artifact"
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(state))
    summary = OUT / "SUMMARY"
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "arms": state, "registered_phase_offset_s": 1., "registered_seed": 10060108, "phase_geometry_lower_bound_m": phase_lipschitz_bound, "new_formal_tasks": 0,
    }))
    child = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", tasks, once,
                   *([child] if child.is_file() else []), *closures])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
