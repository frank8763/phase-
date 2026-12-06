"""Qualify geometrically admitted prospective layouts with one static reference."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2670_prospective_four_method_layouts"
WAVE = "phase-v2672-prospective-static-reference"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 20400
    os.chdir(ROOT)
    previous = "phase-v2670-prospective-four-method-layouts"
    while not (PRIOR / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", previous]).returncode:
            raise RuntimeError("The prospective geometry queue has no owner or terminal record")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    old = load(EXP / "v2519_heldout_layout_extension_four_methods/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    geometry = PRIOR / "drive/RESULT.json"
    receipt = helper.receipt(previous + "-readout")
    binder.bound_git(base, geometry, receipt)
    template = RUNS / "v2519_heldout_layout_extension_four_methods/SOURCE_READBACK.json"
    template_receipt = helper.receipt("phase-v2519-heldout-layout-extension-four-methods-summary")
    binder.bound_git(base, template, template_receipt)
    inherited = base.read(template)["files"]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    sources = [geometry, receipt, template, template_receipt, *(HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")),
               *(EXP / "v2513_heldout_map_native_admission" / name for name in ("run.py", "scene.py"))]
    cases = base.read(geometry)["cases"]
    assert len(cases) == 6
    states, tasks = {}, {}
    for case in cases:
        key = case["task"]["task_id"]
        states[key] = {"geometry": case["status"], "native_zero": "unexecuted", "reference": "unexecuted"}
        if case["status"] == "PLANNED_FULL_POSE":
            assert case["continuous_clearance_m"] >= .30
            tasks[key] = case["task"]
            scope = OUT / key
            scope.mkdir()
            zero_scope = OUT / "admission" / key
            zero_scope.mkdir(parents=True)
            for path, value in ((scope / "PUBLIC_MAP.json", case["public_map"]),
                                (zero_scope / "PUBLIC_MAP.json", case["public_map"]),
                                (zero_scope / "TASK.json", case["task"])):
                record.save(path, record.transport.encoded(value))
                sources.append(path)
    tasks_file = OUT / "TASKS.json"
    record.save(tasks_file, record.transport.encoded({"tasks": tasks}))
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.extend((tasks_file, once))
    freeze(base, record, sources, "Bind native-zero and one reference per admitted prospective layout", remote, inherited)
    if tasks:
        shutil.copyfile(remote, OUT / "admission/SOURCE_READBACK.json")
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for key in tasks:
        if time.monotonic() + 1050 > deadline:
            break
        label = key.replace("_", "-")
        row = states[key]
        scope = OUT / "admission" / key / "REFERENCE"
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            log = helper.invoke(base, label, "measure", 150)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        zero_receipt = helper.publish(base, f"{label}-native-zero", scope, [*sources, remote, log, OUT / "OWNED_CHILD"])
        publications.append(zero_receipt)
        result = scope / "drive/RESULT.json"
        if not result.is_file():
            row["native_zero"] = "technical_censor"
            continue
        binder.bound_git(base, result, zero_receipt)
        assert base.read(result)["passed"]
        row["native_zero"] = "admitted"
        index = indexer.indexed_members(base, zero_receipt, token)
        files = {}
        for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
            path = scope / "drive/vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            files[relative] = index[relative]
        reference_inputs = OUT / key / "REFERENCE_INPUTS.json"
        record.save(reference_inputs, record.transport.encoded({"files": files,
                    "native_zero_release_id": base.read(zero_receipt)["release_id"]}))
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            log = helper.invoke(base, label, "reference", 660)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / key / "REFERENCE"
        ref_receipt = helper.publish(base, f"{label}-reference", scope,
                                     [*sources, remote, log, zero_receipt, reference_inputs, OUT / "OWNED_CHILD"])
        publications.append(ref_receipt)
        result = scope / "drive/RESULT.json"
        row["reference"] = "technical_censor"
        if result.is_file() and old.ready(base, scope / "drive", old.REFERENCE_AUDITS):
            binder.bound_git(base, result, ref_receipt)
            row["reference"] = old.physical_label(base.read(result))
            row["release_id"] = base.read(ref_receipt)["release_id"]
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"layouts": states, "new_formal_method_assignments": 0}))
    proof = helper.publish(base, "summary", summary.parent.parent, [*sources, remote, *publications])
    binder.bound_git(base, summary, proof)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
