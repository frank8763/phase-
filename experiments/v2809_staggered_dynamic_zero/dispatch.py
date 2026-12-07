"""Bind the new staggered geometry and measure both frozen natural resets."""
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
ORIGINAL = EXP / "v2731_new_layout_dynamic_zero"
STATIC = RUNS / "v2806_staggered_native_qualification"
GEOMETRY = RUNS / "v2808_staggered_actor_geometry"
GEOMETRY_WAVE = "phase-v2808-staggered-actor-geometry"
WAVE = "phase-v2809-staggered-dynamic-zero"
LAYOUTS = ("north_staggered_opening_negative_offset",)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 1050
    while not (GEOMETRY / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", GEOMETRY_WAVE]).returncode:
            assert (GEOMETRY / "QUEUE_EXIT").is_file(), "Staggered geometry lacks an owned terminal ledger"
            break
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(GEOMETRY)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    original = load(ORIGINAL / "dispatch.py", "phase_v2738_registered_public_strip")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    geometry = GEOMETRY / "drive/RESULT.json"
    geometry_source = GEOMETRY / "SOURCE_READBACK.json"
    registration = EXP / GEOMETRY.name / "REGISTRATION.json"
    geometry_receipt = helper.receipt(GEOMETRY_WAVE + "-readout")
    index = indexer.indexed_members(base, geometry_receipt, token)
    for path in (geometry, geometry_source, registration):
        proof = binder.bound_git(base, path, geometry_receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == index[name]
    config, findings = base.read(registration), base.read(geometry)["cases"]
    prior_source = RUNS / ORIGINAL.name / "SOURCE_READBACK.json"
    prior_receipt = helper.receipt("phase-v2731-new-layout-dynamic-zero-summary")
    binder.bound_git(base, prior_source, prior_receipt)
    static_source = STATIC / "SOURCE_READBACK.json"
    static_receipt = helper.receipt("phase-v2806-staggered-native-qualification-summary")
    verify_members = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    verify_members(base, indexer, token, static_receipt, [static_source])
    static_files = base.read(static_source)["files"]
    inherited = {name: digest for name, digest in base.read(prior_source)["files"].items()
                 if name.startswith(("experiments/", "runtime/")) or Path(name).suffix == ".so"}
    build = RUNS / "v2326_global_static_bound_allocator/BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    assert binder.digest(record, binary) == base.read(build)["binary_sha256"]
    sources = [geometry, geometry_source, registration, geometry_receipt, prior_source, prior_receipt,
               static_source, static_receipt, build, binary, ORIGINAL / "run.py",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    states, tasks = {}, []
    cases = {case["layout"]: case for case in config["cases"]}
    for layout in LAYOUTS:
        case, row = cases[layout], findings[layout]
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
            actor = {**config["actor"], "anchor_xy": case["anchor_xy"], "axis_xy": case["axis_xy"]}
            assert row["actor"] == actor and witness["lower_m"] >= config["forecast_floor_m"]
            task = {**base.read(static_scope / "TASK.json"), "task_id": key, "dynamic": True,
                    "seed": case["seed"], "phase": phase["phase_rad"], "actor": actor,
                    "oracle_wait_s": witness["delay_s"], "nominal_clearance_lower_m": witness["lower_m"],
                    "actor_static_clearance_lower_m": row["actor_sweep_static_lower_m"]}
            tasks.append((key, task, base.read(static_scope / "PUBLIC_MAP.json"), original.public_strip(case)))
    assert len(states) == len(tasks) == 2
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    for key, task, public, strip in tasks:
        scope = OUT / key
        scope.mkdir()
        for name, value in (("TASK.json", task), ("PUBLIC_MAP.json", public), ("PUBLIC_STRIP.json", strip)):
            path = scope / name
            record.save(path, record.transport.encoded(value))
            sources.append(path)
    freeze(base, record, sources, "Freeze the two new staggered north dynamic resets with the original measurement worker", frozen, inherited)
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
        receipt = helper.publish(base, f"{label}-native-zero", scope, [*sources, frozen, console, owner])
        publications.append(receipt)
        state = states[key]
        state["release_id"] = base.read(receipt)["release_id"]
        result = scope / "drive/RESULT.json"
        if not result.is_file():
            verify_members(base, indexer, token, receipt, [scope / "drive/FAILURE.json"])
            state["qualification"] = "technical_censor"
            break
        verify_members(base, indexer, token, receipt, [result])
        value = base.read(result)
        assert value["new_physical_steps"] == 0
        state["qualification"] = "admitted" if value["passed"] else "safety_refusal"

    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"conditions": states, "new_physical_steps": 0, "new_formal_outcomes": 0}))
    receipt = helper.publish(base, "summary", result.parent.parent, [*sources, frozen, owner, *publications])
    verify_members(base, indexer, token, receipt, [result])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
