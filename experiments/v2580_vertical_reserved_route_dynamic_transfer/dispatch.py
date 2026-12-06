"""Run the same reserved reference in the two original dynamic phases."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2549_vertical_full_stop_reference"
STATIC = RUNS / "v2519_heldout_layout_extension_four_methods"
RESERVED = RUNS / "v2579_vertical_local_reserve_static_reference"
WAVE = "phase-v2580-vertical-reserved-route-dynamic-transfer"
PHASES = ("horizontal_east_limit", "horizontal_west_limit")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR, RESERVED):
        assert (scope / "QUEUE.once").is_file()
        verify_closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend(EXP / name for name in ("v2547_vertical_dynamic_native_zero/horizontal_axis.py",
                   "v2522_heldout_dynamic_zero_admission/run.py", "v2531_heldout_dynamic_steering_gate/steering_certificate.py",
                   "v2352_online_entry_trace_validation/screen.py", "v2385_shifted_certificates_attribution/screen.py"))
    raw = {}

    def bind(tag, metadata, data=()):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for path in metadata:
            binder.bound_git(base, path, receipt)
            sources.append(path)
        if data:
            members = indexer.indexed_members(base, receipt, token)
            for path in data:
                relative = str(path.relative_to(ROOT))
                assert binder.digest(record, path) == members[relative], relative
                raw[relative] = members[relative]

    prior_result = RESERVED / "SUMMARY/drive/RESULT.json"
    bind("phase-v2579-vertical-local-reserve-static-reference-summary", (prior_result,))
    qualification = base.read(prior_result)
    assert qualification["reference"] == "strict_arrival" and qualification["prediction"] == "admitted"
    task_file = RESERVED / "TASKS.json"
    static_drive = RESERVED / "vertical_offset_corridor/REFERENCE/drive"
    bind("phase-v2579-vertical-local-reserve-static-reference-reference", (task_file, static_drive / "RESULT.json"))
    bind("phase-v2579-vertical-local-reserve-static-reference-certificate",
         (RESERVED / "vertical_offset_corridor/CERTIFICATE/drive/RESULT.json",))
    replacement = base.read(task_file)["tasks"]["vertical_offset_corridor"]
    expected = ("start_xy", "goal_xy", "start_yaw", "goal_yaw", "frame", "layout_id", "stop_native", "pose_stop_radius_m")
    original_tasks = {}
    for key in PHASES:
        anchor = PRIOR / key
        drive = anchor / "REFERENCE/drive"
        tag = "phase-v2549-vertical-full-stop-reference-" + key.replace("_", "-") + "-full-stop"
        bind(tag, (anchor / "TASK.json", anchor / "PUBLIC_MAP.json", drive / "RESULT.json", drive / "REPLAY.json"),
             tuple(drive / "vehicle" / name for name in (
                 "SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb", "NATIVE_TRACE.npz")))
        assert base.read(drive / "RESULT.json")["passed"]
        task = base.read(anchor / "TASK.json")
        assert all(task[name] == replacement[name] for name in expected)
        assert task["path"] != replacement["path"]
        original_tasks[key] = {**task, **{name: replacement[name] for name in (
            "path", "path_length_m", "continuous_static_clearance_lower_m")}}
    build = STATIC / "BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    assert binder.digest(record, binary) == base.read(build)["binary_sha256"]
    sources.extend((build, binary))
    assert all(path.is_file() for path in sources)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    for key, task in original_tasks.items():
        destination = OUT / key / "TASK.json"
        destination.parent.mkdir()
        record.save(destination, record.transport.encoded(task))
        sources.append(destination)
    sources.append(once)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze the same reserved route for both original horizontal-actor phases", remote, raw)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    statuses, publications = {}, []
    for key in PHASES:
        label = key.replace("_", "-")
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(saved)
        try:
            console = helper.invoke(base, label, "capture", 1500)
        finally:
            with base.locks():
                assert not gate.exists()
                saved.rename(gate)
        scope, owner = OUT / key, OUT / "OWNED_CHILD"
        drive = scope / "drive"
        certificates = drive / "REFERENCE_CERTIFICATES.jsonl"
        extras = [file for file in (owner, certificates) if file.is_file()]
        receipt = helper.publish(base, label, scope, [*sources, remote, console, *extras])
        publications.append(receipt)
        result = drive / "RESULT.json"
        if result.is_file():
            for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
                proof = drive / (name + ".json")
                binder.bound_git(base, proof, receipt)
                assert base.read(proof)["passed"]
            status = base.read(result)
        else:
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            status = {"classification": "technical_censor", "physical_steps": base.read(failure).get("physical_steps")}
        status["release_id"] = base.read(receipt)["release_id"]
        statuses[key] = status
    aggregate = OUT / "SUMMARY/drive/RESULT.json"
    aggregate.parent.mkdir(parents=True)
    record.save(aggregate, record.transport.encoded({"conditions": statuses, "new_formal_outcomes": 0}))
    end = helper.publish(base, "summary", aggregate.parent.parent, [once, remote, *publications])
    binder.bound_git(base, aggregate, end)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
