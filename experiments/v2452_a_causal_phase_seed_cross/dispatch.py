"""Freeze all crossed conditions and execute each new matched pair once."""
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
OUT = RUNS / "v2452_a_causal_phase_seed_cross"
ANCHOR = RUNS / "v2450_a_bounded_causal_timing_transfer"
PARENT = RUNS / "v2439_a_causal_paired_navigation"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
CELLS = {"p2-s06": (2, 10060106), "p1-s07": (1, 10060107), "p2-s07": (2, 10060107)}
WAVE = "phase-v2452-a-causal-phase-seed-cross"
FLOOR = .24353421020226934


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cell_helper(helper, label):
    return SimpleNamespace(
        invoke=lambda base, arm, stage, cap: helper.invoke(base, f"{label}-{arm}", stage, cap),
        publish=lambda base, name, scope, source: helper.publish(base, f"{label}-{name}", scope, source),
    )


def run_cell(base, binding, indexer, transfer, helper, label, frozen, source, state, overall_deadline):
    deadline = min(overall_deadline, time.monotonic()+2640)
    record = base.record
    scoped = cell_helper(helper, label)
    folder = OUT / label
    log = scoped.invoke(base, "entry", "measure", 120)
    scope = folder / CASE / "REFERENCE"
    material = [*source, frozen, log]
    measurement = scoped.publish(base, "measurement", scope, material)
    receipts = [measurement]
    drive = scope / "drive"
    report = drive / "RESULT.json"
    if not report.is_file():
        for row in state.values():
            row["reason"] = "no_terminal_measurement_artifact"
        return receipts
    binding.bound_git(base, report, measurement)
    result = base.read(report)
    assert result["new_physical_steps"] == 0 and result["acquired_actual_native_zero_packet"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    archive = indexer.indexed_members(base, measurement, token)
    actual = {}
    for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
        file = drive / "vehicle" / name
        relative = str(file.relative_to(ROOT))
        expected = archive[relative]
        assert binding.digest(record, file) == expected, relative
        actual[relative] = expected
    definition = base.read(folder / "TASKS.json")["tasks"][CASE]
    for arm in ARMS:
        certificate = result["initial_certificates"].get("0" if arm == "stationary" else "250")
        if not certificate or not certificate["admitted"]:
            state[arm]["reason"] = "initial_causal_certificate_unavailable_or_refused"
            continue
        arm_dir = folder / arm
        arm_dir.mkdir()
        prereg = arm_dir / "REGISTERED_CERTIFICATES.json"
        preflight = arm_dir / "PREFLIGHT.json"
        candidate = arm_dir / "CANDIDATE_TASKS.json"
        record.save(prereg, record.transport.encoded({"initial": certificate}))
        record.save(preflight, record.transport.encoded({"passed": True,
            "actual_reference_first_packet_sha256": result["actual_reference_first_packet_sha256"]}))
        record.save(candidate, record.transport.encoded({"tasks": {"visible_crossing_B": definition}}))
        arm_proof = arm_dir / "SOURCE_READBACK.json"
        extras = [*source, frozen, report, measurement, prereg, preflight, candidate]
        transfer.git_scope(base, record, extras, f"Bind {label}/{arm} actual first-packet evidence", arm_proof, actual)
        admission = arm_dir / "ADMISSION_READBACK.json"
        record.save(admission, arm_proof.read_bytes())
        finished = transfer.arm_result(base, binding, scoped, arm_dir / CASE / "NAVIGATE", arm,
                                      [*extras, arm_proof, admission], state[arm], deadline)
        if finished:
            receipts.append(finished)
    return receipts


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    overall_deadline = time.monotonic()+8000
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    verify_closed(ANCHOR)
    geometry = RUNS / "v2445_a_observed_paths_phase_transfer"
    verify_closed(geometry)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase A1 crossed phase and sensing seed with fixed two-checkpoint policy."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    base_tasks = ANCHOR / "TASKS.json"
    anchor_receipt = helper.receipt("phase-v2450-a-bounded-causal-timing-transfer-summary")
    assignments = ANCHOR / "ASSIGNMENTS.json"
    for path in (base_tasks, assignments):
        binding.bound_git(base, path, anchor_receipt)
    anchor_task = base.read(base_tasks)["tasks"][CASE]
    assert anchor_task["seed"] == 10060106 and anchor_task["stop_native"] == 2200
    geometry_receipt = helper.receipt("phase-v2445-a-observed-paths-phase-transfer-readout")
    witness = geometry / "drive/RESULT.json"
    binding.bound_git(base, witness, geometry_receipt)
    case = base.read(witness)["cases"][0]
    assert case["archive"].startswith("runs/v2439_")
    values = {item["phase_offset_s"]: item["sampled_clearance_m"] for item in case["shifted_geometry"]}
    omega = anchor_task["actor"]["omega_rad_s"]
    bounds = {1: values[0]-omega*anchor_task["actor"]["amplitude_m"], 2: values[2]}
    assert all(value >= FLOOR for value in bounds.values())
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    tasks = []
    design = {}
    for label, (shift, seed) in CELLS.items():
        folder = OUT / label
        folder.mkdir()
        task = {**anchor_task, "phase": anchor_task["phase"]+(shift-1)*omega, "seed": seed,
                "nominal_clearance_lower_m": min(anchor_task["nominal_clearance_lower_m"], bounds[shift])}
        path = folder / "TASKS.json"
        record.save(path, record.transport.encoded({"tasks": {CASE: task}}))
        tasks.append(path)
        design[label] = {"phase_advance_s": shift, "seed": seed, "geometry_lower_bound_m": bounds[shift]}
    registered = OUT / "REGISTERED_CELLS.json"
    record.save(registered, record.transport.encoded({"new_cells": design,
        "anchor": {"phase_advance_s": 1, "seed": 10060106, "release_id": base.read(anchor_receipt)["release_id"]}}))
    sources = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    sources += [*tasks, registered, once, assignments, base_tasks, anchor_receipt, witness, geometry_receipt]
    sources += [EXP / name for name in ("v2450_a_bounded_causal_timing_transfer/continuation.py",
        "v2450_a_bounded_causal_timing_transfer/dispatch.py", "v2439_a_causal_paired_navigation/run.py",
        "v2421_a_active_view_capture/audit.py", "v2437_a_causal_full_ray_history/screen.py",
        "v2352_online_entry_trace_validation/screen.py", "v2299_visible_crossing_reference/scene.py")]
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, sources, "Freeze all three crossed phase and sensing seed cells", frozen)
    for label in CELLS:
        record.save(OUT / label / "SOURCE_READBACK.json", frozen.read_bytes())
    state = {label: {arm: {"classification": "unexecuted", "physical_native": 0} for arm in ARMS} for label in CELLS}
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    closures = []
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for label in CELLS:
            if time.monotonic()+1020 > overall_deadline:
                break
            summary = OUT / label / "CELL_ASSIGNMENTS.json"
            try:
                closures.extend(run_cell(base, binding, indexer, transfer, helper, label, frozen, sources,
                                         state[label], overall_deadline))
            finally:
                record.save(summary, record.transport.encoded(state[label]))
                record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(state))
            closures.append(summary)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    summary = OUT / "SUMMARY"
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "new_cells": state, "anchor_assignments": base.read(assignments),
        "new_formal_tasks": 0, "condition_order": list(CELLS),
    }))
    child = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", registered, once,
                   *([child] if child.is_file() else []), *closures])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
