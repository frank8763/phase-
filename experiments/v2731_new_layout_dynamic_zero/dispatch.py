"""Dispatch one isolated natural-reset check per qualifying phase."""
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
GEOMETRY = RUNS / "v2730_new_layout_actor_geometry"
GEOMETRY_WAVE = "phase-v2730-new-layout-actor-geometry"
STATIC = RUNS / "v2727_new_layout_native_qualification"
WAVE = "phase-v2731-new-layout-dynamic-zero"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def public_strip(case):
    cross_axis = 1 if case["axis_xy"][0] == 1. else 0
    center = case["anchor_xy"][cross_axis]
    lo, hi = [-5., -5.], [5., 5.]
    lo[cross_axis], hi[cross_axis] = round(center - .32, 8), round(center + .32, 8)
    return {"lo_xy": lo, "hi_xy": hi}


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 5400
    while not (GEOMETRY / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", GEOMETRY_WAVE]).returncode:
            assert (GEOMETRY / "QUEUE_EXIT").is_file(), "Geometry lacks an owned terminal ledger"
            break
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(GEOMETRY)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    receipt = helper.receipt(GEOMETRY_WAVE + "-readout")
    indexed = indexer.indexed_members(base, receipt, token)
    geometry, geometry_source = (GEOMETRY / name for name in ("drive/RESULT.json", "SOURCE_READBACK.json"))
    registration = EXP / "v2730_new_layout_actor_geometry/REGISTRATION.json"
    for path in (geometry, geometry_source, registration):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == indexed[name]
    config, findings = base.read(registration), base.read(geometry)["cases"]
    assert len(config["cases"]) == len(findings) == 4
    inherited = dict(base.read(geometry_source)["files"])
    static_source = STATIC / "SOURCE_READBACK.json"
    static_receipt = helper.receipt("phase-v2727-new-layout-native-qualification-summary")
    binder.bound_git(base, static_source, static_receipt)
    static_files = base.read(static_source)["files"]
    worker_files = [EXP / name for name in ("v2706_north_dynamic_native_zero/scene.py",
                    "v2299_visible_crossing_reference/scene.py", "v2513_heldout_map_native_admission/scene.py",
                    "v2531_heldout_dynamic_steering_gate/steering_certificate.py", "v2305_crossing_brake/screen.py",
                    "v858_nav2_verified/vehicle.py", "v2390_dense_causal_prospective/run.py",
                    "v2326_global_static_bound_allocator/run_fixed.py")]
    build = RUNS / "v2326_global_static_bound_allocator/BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    assert binder.digest(record, binary) == base.read(build)["binary_sha256"]
    sources = [geometry, geometry_source, registration, receipt, static_source, static_receipt, build, binary,
               *worker_files, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    states, tasks = {}, []
    for case in config["cases"]:
        layout = case["layout"]
        row = findings[layout]
        for phase in config["phases"]:
            key = f"{layout}_{phase['key']}"
            states[key] = {"layout": layout, "phase": phase["key"], "qualification": "unexecuted", "geometry": row["status"]}
            if row["status"] != "geometry_admitted":
                continue
            static_scope = STATIC / layout
            for path in (static_scope / "TASK.json", static_scope / "PUBLIC_MAP.json"):
                name = str(path.relative_to(ROOT))
                assert inherited.setdefault(name, static_files[name]) == static_files[name]
            witness = row["earliest_individual_delays"][phase["key"]]
            assert witness["lower_m"] >= config["forecast_floor_m"]
            actor = {**config["actor"], "anchor_xy": case["anchor_xy"], "axis_xy": case["axis_xy"]}
            assert row["actor"] == actor
            task = {**base.read(static_scope / "TASK.json"), "task_id": key, "dynamic": True,
                    "seed": case["seed"], "phase": phase["phase_rad"], "actor": actor,
                    "oracle_wait_s": witness["delay_s"], "nominal_clearance_lower_m": witness["lower_m"],
                    "actor_static_clearance_lower_m": row["actor_sweep_static_lower_m"]}
            tasks.append((key, task, base.read(static_scope / "PUBLIC_MAP.json"), public_strip(case)))
    assert len(states) == 8
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    for key, task, public_map, strip in tasks:
        scope = OUT / key
        scope.mkdir()
        for name, value in (("TASK.json", task), ("PUBLIC_MAP.json", public_map), ("PUBLIC_STRIP.json", strip)):
            path = scope / name
            record.save(path, record.transport.encoded(value))
            sources.append(path)
    freeze(base, record, sources, "Freeze eight new-layout dynamic reset slots and their matched public strips",
           frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for key, *_ in tasks:
        if time.monotonic() + 300 > deadline:
            break
        label = key.replace("_", "-")
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "measure", 180)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / key / "REFERENCE"
        proof = helper.publish(base, f"{label}-native-zero", scope, [*sources, frozen, console, owner])
        publications.append(proof)
        state = states[key]
        state["release_id"] = base.read(proof)["release_id"]
        result = scope / "drive/RESULT.json"
        if not result.is_file():
            binder.bound_git(base, scope / "drive/FAILURE.json", proof)
            state["qualification"] = "technical_censor"
            break
        binder.bound_git(base, result, proof)
        value = base.read(result)
        assert value["new_physical_steps"] == 0
        state["qualification"] = "admitted" if value["passed"] else "safety_refusal"

    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"conditions": states, "new_physical_steps": 0, "new_formal_outcomes": 0}))
    proof = helper.publish(base, "summary", result.parent.parent, [*sources, frozen, owner, *publications])
    binder.bound_git(base, result, proof)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
