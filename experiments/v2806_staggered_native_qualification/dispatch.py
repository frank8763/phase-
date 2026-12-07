"""Execute the frozen native-zero and reference checks for the new geometry."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
GEOMETRY = RUNS / "v2805_staggered_opening_geometry"
WAVE = "phase-v2806-staggered-native-qualification"
REFERENCE_SOURCE = EXP / "v2727_new_layout_native_qualification/run.py"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    item = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(item)
    return item


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(GEOMETRY)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    retry = REFERENCE_SOURCE.with_name("transport_recovery.py")
    load(retry).retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    inherited = {}

    def bind(tag, files, raw=()):
        receipt = helper.receipt(tag)
        for key, digest in binder(base, indexer, token, receipt, files, release_only=raw).items():
            assert inherited.setdefault(key, digest) == digest, key
        sources.extend((receipt, *(path for path in files if path not in raw)))
        return receipt

    geometry = GEOMETRY / "drive/RESULT.json"
    bind("phase-v2805-staggered-opening-geometry-readout", [geometry, GEOMETRY / "SOURCE_FREEZE.json"])
    bind("phase-v2727-new-layout-native-qualification-summary",
         [REFERENCE_SOURCE, REFERENCE_SOURCE.with_name("signed_reference_model.py"), retry])
    for old, tag in (("v2637_staggered_signed_reference_physical", "phase-v2637-staggered-signed-reference-physical-readout"),
                     ("v2672_prospective_static_reference", "phase-v2672-prospective-static-reference-summary")):
        manifest = RUNS / old / "SOURCE_READBACK.json"
        bind(tag, [manifest])
        for key, digest in base.read(manifest)["files"].items():
            assert inherited.setdefault(key, digest) == digest, key
    for key, digest in inherited.items():
        assert record.transport.sha((ROOT / key).read_bytes()) == digest, key
    rows = base.read(geometry)["cases"]
    states = {case["task"]["task_id"]: {"geometry": case["status"], "native_zero": "unexecuted", "prediction": "unexecuted"}
              for case in rows}
    assert len(states) == 4
    admitted, = (case for case in rows if case["status"] == "PLANNED_FULL_POSE")
    task = admitted["task"]
    key = task["task_id"]
    assert key == "north_staggered_opening_negative_offset" and admitted["continuous_clearance_m"] >= .30
    label = key.replace("_", "-")
    scope = OUT / key
    scope.mkdir()
    for name, value in (("TASK.json", {**task, "signed_path": [[*pose, 1] for pose in task["path"]]}),
                        ("PUBLIC_MAP.json", admitted["public_map"])):
        path = scope / name
        record.save(path, record.transport.encoded(value))
        sources.append(path)
    once, remote, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Bind the new staggered north route for exact model and brake qualification", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    evidence = []

    def invoke(stage, seconds):
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            return helper.invoke(base, label, stage, seconds)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)

    console = invoke("measure", 150)
    native = scope / "REFERENCE/drive"
    native_result = native / "RESULT.json"
    native_receipt = helper.publish(base, "native-zero", native.parent, [*sources, remote, owner, console])
    evidence.append(native_receipt)
    states[key]["native_zero"] = "technical_censor"
    if native_result.is_file():
        raw = [native / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb")]
        digests = binder(base, indexer, token, native_receipt, [native_result, *raw], release_only=raw)
        assert base.read(native_result)["passed"] and base.read(native_result)["new_physical_steps"] == 0
        states[key]["native_zero"] = "admitted"
        zero = scope / "ZERO_INPUTS.json"
        record.save(zero, record.transport.encoded({"files": {str(path.relative_to(ROOT)): digests[str(path.relative_to(ROOT))]
            for path in raw}, "release_id": base.read(native_receipt)["release_id"]}))
        console = invoke("screen", 600)
        prediction = scope / "PREDICTION/drive"
        result = prediction / "RESULT.json"
        requests = prediction / "SIGNED_REQUESTS.json"
        extras = [requests] if requests.is_file() else []
        receipt = helper.publish(base, "prediction", prediction.parent, [*sources, remote, owner, console, zero, native_receipt, *extras])
        evidence.append(receipt)
        states[key]["prediction"] = "technical_censor"
        if result.is_file():
            binder(base, indexer, token, receipt, [result, *extras])
            row = base.read(result)
            assert row["completed"] and row["new_physical_steps"] == 0
            states[key].update(prediction="admitted" if row["selected"] is not None else "reference_not_qualified",
                               result=row, release_id=base.read(receipt)["release_id"])
        else:
            binder(base, indexer, token, receipt, [prediction / "FAILURE.json"])
    else:
        binder(base, indexer, token, native_receipt, [native / "FAILURE.json"])

    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"layouts": states, "new_physical_steps": 0, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [*sources, remote, owner, *evidence])
    binder(base, indexer, token, receipt, [summary])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
