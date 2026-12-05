"""Run the unchanged second-start A policy at a single new actor phase."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2456-a-second-start-phase-transfer"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
LABEL = "p1-original-seed"
CELLS = {LABEL: (1, 10060001)}
PARENT = RUNS / "v2441_second_a_active_observation"
REFERENCE = RUNS / "v2362_crossing_a_second_visible_reference"
SCREEN = RUNS / "v2442_second_a_transfer_screen"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 2640
    previous = RUNS / "v2455_a_causal_phase_seed_final_readout"
    assert (previous / "QUEUE_EXIT").read_text().strip() == "0"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    arm_runner = SimpleNamespace(
        invoke=lambda base, arm, operation, cap: helper.invoke(base, f"{LABEL}-{arm}", operation, cap),
        publish=helper.publish,
    )
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api

    anchors = []

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        anchors.extend((path, receipt))
        return base.read(path)

    old_task = PARENT / "CANDIDATE_TASKS.json"
    task = bind(old_task, "phase-v2441-second-a-active-observation-capture")["tasks"]["visible_crossing_B"]
    assert task["start_xy"] == [-4., -1.92] and task["seed"] == CELLS[LABEL][1]
    assert task["task_id"] == CASE and task["stop_native"] == 2200
    comparison = bind(RUNS / "v2444_a_two_start_results/drive/RESULT.json",
                      "phase-v2444-a-two-start-results-readout")
    assert comparison["same_initial_state_and_first_packet"]
    bind(previous / "drive/RESULT.json", "phase-v2455-a-causal-phase-seed-final-readout-summary")
    geometry = bind(RUNS / "v2445_a_observed_paths_phase_transfer/drive/RESULT.json",
                    "phase-v2445-a-observed-paths-phase-transfer-readout")
    case, = [row for row in geometry["cases"] if row["archive"].startswith("runs/v2443_")]
    reference, = [row for row in case["shifted_geometry"] if row["phase_offset_s"] == 2]
    omega, amplitude = (task["actor"][name] for name in ("omega_rad_s", "amplitude_m"))
    lower = reference["sampled_clearance_m"] - omega * amplitude
    assert lower >= .24353421020226934
    task["phase"] += omega
    task["nominal_clearance_lower_m"] = min(task["nominal_clearance_lower_m"], lower)

    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    once = OUT / "QUEUE.once"
    with base.locks(), once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    folder = OUT / LABEL
    folder.mkdir()
    tasks = folder / "TASKS.json"
    record.save(tasks, record.transport.encoded({"tasks": {CASE: task}}))
    registered = OUT / "REGISTERED_CONDITION.json"
    record.save(registered, record.transport.encoded({
        "phase_advance_s": 1, "seed": task["seed"], "sampled_geometry_lower_bound_m": lower,
        "checkpoint_native": 3000, "commitment_native": 3400, "stop_native": 2200,
    }))
    source = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    source += [*anchors, once, registered, tasks]
    source += [EXP / name for name in (
        "v2443_second_a_paired_navigation/run.py", "v2454_a_causal_phase_seed_last_cell/run.py",
        "v2454_a_causal_phase_seed_last_cell/audit.py", "v2450_a_bounded_causal_timing_transfer/continuation.py",
        "v2439_a_causal_paired_navigation/run.py", "v2437_a_causal_full_ray_history/screen.py",
        "v2421_a_active_view_capture/audit.py", "v2352_online_entry_trace_validation/screen.py",
        "v2299_visible_crossing_reference/scene.py",
    )]
    frozen = folder / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the second A start at one new phase", frozen)
    state = {arm: {"classification": "unexecuted", "physical_native": 0} for arm in ARMS}
    closures = []
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, LABEL + "-entry", "measure", 120)
        measurement = folder / CASE / "REFERENCE"
        proof = helper.publish(base, "measurement", measurement, [*source, frozen, console])
        closures.append(proof)
        drive = measurement / "drive"
        result_path = drive / "RESULT.json"
        if result_path.is_file():
            binder.bound_git(base, result_path, proof)
            result = base.read(result_path)
            assert result["new_physical_steps"] == 0 and result["acquired_actual_native_zero_packet"]
            token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
            index = indexer.indexed_members(base, proof, token)
            measured = {}
            for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
                path = drive / "vehicle" / name
                relative = str(path.relative_to(ROOT))
                assert binder.digest(record, path) == index[relative]
                measured[relative] = index[relative]
            for arm in ARMS:
                initial = result["initial_certificates"].get("0" if arm == "stationary" else "250")
                if not initial or not initial["admitted"]:
                    state[arm]["reason"] = "initial_causal_certificate_unavailable_or_refused"
                    continue
                directory = folder / arm
                directory.mkdir()
                certificate = directory / "INITIAL_CERTIFICATE.json"
                record.save(certificate, record.transport.encoded(initial))
                candidate = directory / "CANDIDATE_TASKS.json"
                record.save(candidate, record.transport.encoded({"tasks": {"visible_crossing_B": task}}))
                preflight = directory / "PREFLIGHT.json"
                record.save(preflight, record.transport.encoded({"passed": True,
                    "actual_reference_first_packet_sha256": result["actual_reference_first_packet_sha256"]}))
                frozen_arm = directory / "SOURCE_READBACK.json"
                admission = directory / "ADMISSION_READBACK.json"
                extras = [*source, frozen, result_path, proof, certificate, candidate, preflight]
                transfer.git_scope(base, record, extras, f"Bind the second A {arm} arm", frozen_arm, measured)
                record.save(admission, frozen_arm.read_bytes())
                receipt = transfer.arm_result(base, binder, arm_runner, directory / CASE / "NAVIGATE",
                                              arm, [*extras, frozen_arm, admission], state[arm], deadline)
                if receipt:
                    closures.append(receipt)
        else:
            for outcome in state.values():
                outcome["reason"] = "no_terminal_measurement_artifact"
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(state))

    summary = OUT / "SUMMARY"
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "registered_condition": base.read(registered), "arms": state, "new_formal_tasks": 0,
    }))
    helper.publish(base, "summary", summary, [
        OUT / "ASSIGNMENTS.json", OUT / "OWNED_CHILD", once, registered, *closures,
    ])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
