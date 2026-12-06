"""Bind the new route to the original measured zero-state and certify the run."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
GEOMETRY = RUNS / "v2578_vertical_local_tracking_reserve"
ADMISSION = RUNS / "v2518_heldout_layout_native_admission"
BUILD = RUNS / "v2519_heldout_layout_extension_four_methods/BUILD.json"
WAVE, KEY, METHODS = "phase-v2579-vertical-local-reserve-static-reference", "vertical_offset_corridor", ()


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for parent in (ADMISSION, GEOMETRY):
        assert (parent / "QUEUE.once").is_file()
        closed(parent)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binding = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    limiter = load(EXP / "v2411_static_tracking_reserve_trial/dispatch.py")
    original = load(EXP / "v2519_heldout_layout_extension_four_methods/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    files = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    files.extend(EXP / name for name in ("v2519_heldout_layout_extension_four_methods/run.py",
                 "v2513_heldout_map_native_admission/scene.py", "v2408_vertical_reference_certificate/screen.py",
                 "v2398_vertical_refusal_diagnostic/screen.py", "v2385_shifted_certificates_attribution/screen.py",
                 "v2400_vertical_common_grid/run.py", "v2330_static_terminal_alignment/run_aligned.py"))
    geometry, zero = GEOMETRY / "drive/RESULT.json", ADMISSION / KEY
    geometry_receipt = helper.receipt("phase-v2578-vertical-local-tracking-reserve-readout")
    zero_receipt = helper.receipt("phase-v2518-heldout-layout-native-admission-vertical-offset-corridor-native-zero")
    binding.bound_git(base, geometry, geometry_receipt)
    for name in ("TASK.json", "PUBLIC_MAP.json", "REFERENCE/drive/RESULT.json"):
        bound = zero / name
        binding.bound_git(base, bound, zero_receipt)
        files.append(bound)
    files.extend((geometry, geometry_receipt, zero_receipt))
    result = base.read(geometry)["result"]
    task, previous = result["task"], base.read(zero / "TASK.json")
    assert result["status"] == "PLANNED_FULL_POSE" and result["continuous_clearance_less_reserve_m"] >= .30
    assert set(task) == set(previous) and task["path"] != previous["path"]
    assert all(task[name] == previous[name] for name in task if name not in (
        "path", "path_length_m", "continuous_static_clearance_lower_m"))
    assert base.read(zero / "REFERENCE/drive/RESULT.json")["passed"]
    indexed = indexer.indexed_members(base, zero_receipt, token)
    raw = {}
    for name in ("SETUP.json", "SENSORS.json.gz", "INITIAL_STATE.npz", "scene_model.mjb"):
        path = zero / "REFERENCE/drive/vehicle" / name
        relative = str(path.relative_to(ROOT))
        assert binding.digest(record, path) == indexed[relative]
        raw[relative] = indexed[relative]
    binary = ROOT / base.read(BUILD)["binary_path"]
    assert binding.digest(record, binary) == base.read(BUILD)["binary_sha256"]
    assert all(path.is_file() for path in files)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    scope = OUT / KEY
    scope.mkdir()
    public_map, build, tasks = scope / "PUBLIC_MAP.json", OUT / "BUILD.json", OUT / "TASKS.json"
    record.save(public_map, (zero / "PUBLIC_MAP.json").read_bytes())
    record.save(build, BUILD.read_bytes())
    record.save(tasks, record.transport.encoded({"tasks": {KEY: task}}))
    files.extend((once, public_map, build, binary, tasks))
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, files, "Freeze the shared reserved static reference on the original measured zero state", remote, raw)
    files.append(remote)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    tag = KEY.replace("_", "-")
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, tag, "REFERENCE-drive", 660)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    reference = scope / "REFERENCE"
    drive, owner = reference / "drive", OUT / "OWNED_CHILD"
    extra = [path for name in ("DECISIONS.jsonl", "TRACE_AUDIT.json") if (path := drive / name).is_file()]
    receipt = helper.publish(base, "reference", reference, [*files, console, *extra, *([owner] if owner.exists() else [])])
    result = drive / "RESULT.json"
    proofs = [receipt]
    summary = {"reference": "technical_censor", "prediction": "unexecuted", "new_formal_outcomes": 0}
    if result.is_file() and original.ready(base, drive, original.REFERENCE_AUDITS):
        binding.bound_git(base, result, receipt)
        value = base.read(result)
        summary.update(reference=original.physical_label(value), actual_native=value["actual_native"],
                       terminal_distance_m=value["goal_distance_m"])
        if summary["reference"] == "strict_arrival":
            certificate_input = limiter.bind_certificate(base, scope, receipt)
            certificate = scope / "CERTIFICATE"
            (certificate / "drive").mkdir(parents=True)
            with base.locks():
                gate.rename(saved)
            try:
                log = helper.invoke(base, tag, "certificate", 360)
            finally:
                with base.locks():
                    assert not gate.exists()
                    saved.rename(gate)
            proof = helper.publish(base, "certificate", certificate, [*files, certificate_input, receipt, log])
            proofs.append(proof)
            report = certificate / "drive/RESULT.json"
            if report.is_file():
                binding.bound_git(base, report, proof)
                check = base.read(report)
                summary.update(prediction="admitted" if check["reference_gate_passed"] else "rejected",
                               normal_refusals=check["nominal_refusal_count"])
            else:
                summary["prediction"] = "technical_censor"
    out = OUT / "SUMMARY/drive/RESULT.json"
    out.parent.mkdir(parents=True)
    record.save(out, record.transport.encoded(summary))
    seal = helper.publish(base, "summary", out.parent.parent, [once, remote, *proofs])
    binding.bound_git(base, out, seal)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
