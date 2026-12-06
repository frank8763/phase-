"""Queue measured zero states and guarded reference predictions."""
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
FORWARD = RUNS / "v2670_prospective_four_method_layouts"
SIGNED = RUNS / "v2673_prospective_signed_geometry"
WAVE = "phase-v2674-prospective-braked-reference-screen"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 30000
    os.chdir(ROOT)
    marker = SIGNED / "QUEUE_EXIT"
    while not marker.is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2673-prospective-signed-geometry"]).returncode:
            raise RuntimeError("The signed geometry screen has no active owner or terminal state")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(SIGNED)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "signed_reference_model.py")]
    inherited = {}
    for path, tag in ((FORWARD / "drive/RESULT.json", "phase-v2670-prospective-four-method-layouts-readout"),
                      (SIGNED / "drive/RESULT.json", "phase-v2673-prospective-signed-geometry-readout"),
                      (RUNS / "v2637_staggered_signed_reference_physical/SOURCE_READBACK.json", "phase-v2637-staggered-signed-reference-physical-readout"),
                      (RUNS / "v2672_prospective_static_reference/SOURCE_READBACK.json", "phase-v2672-prospective-static-reference-summary")):
        proof = helper.receipt(tag)
        binder.bound_git(base, path, proof)
        sources.extend((proof, path))
        if path.name == "SOURCE_READBACK.json":
            for name, sha in base.read(path)["files"].items():
                assert inherited.setdefault(name, sha) == sha, name
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    signed = base.read(SIGNED / "drive/RESULT.json")["cases"]
    forward = {case["task"]["task_id"]: case for case in base.read(FORWARD / "drive/RESULT.json")["cases"]}
    states = {key: {"geometry": outcome["status"], "native_zero": "unexecuted", "prediction": "unexecuted"}
              for key, outcome in signed.items()}
    slots = []
    for key in forward:
        if key not in signed or signed[key]["status"] != "PLANNED_SIGNED_FULL_POSE":
            continue
        outcome = signed[key]
        assert outcome["clearance_m"] >= .30
        task = {**forward[key]["task"], "signed_path": outcome["path"]}
        scope = OUT / key
        scope.mkdir()
        for name, value in (("TASK.json", task), ("PUBLIC_MAP.json", forward[key]["public_map"])):
            path = scope / name
            record.save(path, record.transport.encoded(value))
            sources.append(path)
        slots.append(key)
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze both signed reference admissions and full brake prediction", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []

    def invoke(label, action, seconds):
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            return helper.invoke(base, label, action, seconds)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)

    for key in slots:
        if time.monotonic() + 950 > deadline:
            break
        scope = OUT / key
        label = key.replace("_", "-")
        console = invoke(label, "measure", 150)
        native = helper.publish(base, f"{label}-native-zero", scope / "REFERENCE",
                                [*sources, remote, console, OUT / "OWNED_CHILD"])
        publications.append(native)
        result = scope / "REFERENCE/drive/RESULT.json"
        if not result.is_file():
            states[key]["native_zero"] = "technical_censor"
            continue
        binder.bound_git(base, result, native)
        assert base.read(result)["passed"]
        states[key]["native_zero"] = "admitted"
        indexed = indexer.indexed_members(base, native, token)
        files = {}
        for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
            path = scope / "REFERENCE/drive/vehicle" / name
            key_path = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == indexed[key_path]
            files[key_path] = indexed[key_path]
        zero = scope / "ZERO_INPUTS.json"
        record.save(zero, record.transport.encoded({"files": files, "release_id": base.read(native)["release_id"]}))
        console = invoke(label, "screen", 600)
        prediction = scope / "PREDICTION/drive"
        requests = prediction / "SIGNED_REQUESTS.json"
        extras = [requests] if requests.is_file() else []
        verified = helper.publish(base, f"{label}-prediction", prediction.parent,
                                  [*sources, remote, console, zero, native, OUT / "OWNED_CHILD", *extras])
        publications.append(verified)
        result = prediction / "RESULT.json"
        states[key]["prediction"] = "technical_censor"
        if result.is_file():
            binder.bound_git(base, result, verified)
            value = base.read(result)
            if value["selected"] is not None:
                binder.bound_git(base, requests, verified)
            states[key].update(prediction="admitted" if value["selected"] is not None else "reference_not_qualified",
                               result=value, release_id=base.read(verified)["release_id"])

    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"layouts": states, "new_physical_steps": 0, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [*sources, remote, *publications])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
