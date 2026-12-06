"""Bind and execute the ten preregistered east-layout comparison arms."""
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
GRID = OUT / "grid"
ZERO = RUNS / "v2731_new_layout_dynamic_zero"
STATIONARY = RUNS / "v2732_east_dynamic_stationary_reference"
REFERENCE = RUNS / "v2733_east_dynamic_moving_reference"
MOVING = RUNS / "v2710_north_dynamic_moving_reference"  # Archived generic lidar audit.
STATIONARY_WAVE = "phase-v2732-east-dynamic-stationary-reference"
REFERENCE_WAVE = "phase-v2733-east-dynamic-moving-reference"
WAVE = "phase-v2734-east-dynamic-paired-transfer"
LAYOUT = "east_opening_negative_offset"
PHASES = tuple(f"{LAYOUT}_{phase}_axis_limit" for phase in ("positive", "negative"))
ROOT_TICKS = dict.fromkeys(PHASES, 2200)
ANCHORS = {key: STATIONARY / key / "REFERENCE/drive" for key in PHASES}
STRIP = {"lo_xy": [1.23, -5.], "hi_xy": [1.87, 5.]}
ARMS = {f"{key.removeprefix(LAYOUT + '_').removesuffix('_axis_limit')}-{method.lower()}": (key, method)
        for methods in (("RP-CCR", "RP-CCR-AXIS"), ("RPP",), ("DWA",), ("MPPI",))
        for key in PHASES for method in methods}
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
PHYSICAL_SECONDS = 2400


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (REFERENCE / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", REFERENCE_WAVE]).returncode:
            assert (REFERENCE / "QUEUE_EXIT").is_file(), "Moving reference wave lacks an owned terminal record"
            break
        time.sleep(5)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (REFERENCE, STATIONARY, ZERO):
        closed(scope)
    deadline = time.monotonic() + 30000
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    def verify(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
        return base.read(path)

    grid = GRID / "drive/PUBLIC_STATIC_GRID.json"
    assert (OUT / "GRID.once").is_file()
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", WAVE + "-grid"]).returncode != 0
    grid_info = base.read(grid)
    assert len(grid_info["data"]) == 57600
    expected_map = ZERO / PHASES[0] / "PUBLIC_MAP.json"
    assert grid_info["source"] == str(expected_map.relative_to(ROOT))
    assert binder.digest(record, expected_map) == grid_info["source_sha256"]
    console = OUT / "GRID.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", WAVE + "-grid", "--no-pager", "-o", "cat"], stdout=stream, check=True)
    assert "Verified 57600 cells" in console.read_text()

    moving_receipt = helper.receipt(REFERENCE_WAVE + "-summary")
    moving_index = indexer.indexed_members(base, moving_receipt, token)
    moving_summary, moving_source = (REFERENCE / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    moving = verify(moving_summary, moving_receipt, moving_index)["conditions"]
    inherited = dict(verify(moving_source, moving_receipt, moving_index)["files"])
    assert set(moving) == set(PHASES)
    assert all(row.get("passed") and row["classification"] in ("strict_arrival", "safety_refusal", "other_nonarrival")
               for row in moving.values())
    north_source = RUNS / "v2719_north_mid_commitment/SOURCE_READBACK.json"
    north_receipt = helper.receipt("phase-v2719-north-mid-commitment-east-rp-ccr")
    binder.bound_git(base, north_source, north_receipt)
    solver_inputs = {"runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json",
                     "runs/v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py"}
    for name, digest in base.read(north_source)["files"].items():
        if name.startswith(("experiments/", "runtime/")) or Path(name).suffix == ".so" or name in solver_inputs:
            assert inherited.setdefault(name, digest) == digest, name
    assert solver_inputs <= inherited.keys()
    sources = [grid, OUT / "GRID.once", console, moving_summary, moving_source, moving_receipt, north_source, north_receipt,
               EXP / "v2643_staggered_common_public_grid/screen.py", EXP / "v2719_north_mid_commitment/run.py",
               EXP / "v2719_north_mid_commitment/audit.py", EXP / "v2710_north_dynamic_moving_reference/audit.py",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "grid.py", "axis.py", "run.py", "audit.py"))]
    for key in PHASES:
        label = key.replace("_", "-")
        reference_proof = helper.receipt(f"{REFERENCE_WAVE}-{label}-physical")
        reference_index = indexer.indexed_members(base, reference_proof, token)
        for name in ("RESULT.json", *AUDITS):
            path = REFERENCE / key / "drive" / name
            assert verify(path, reference_proof, reference_index)["passed"]
            sources.append(path)
        anchor_proof = helper.receipt(f"{STATIONARY_WAVE}-{label}-full-stop")
        anchor_index = indexer.indexed_members(base, anchor_proof, token)
        drive = ANCHORS[key]
        for name in ("RESULT.json", *AUDITS):
            path = drive / name
            assert verify(path, anchor_proof, anchor_index)["passed"]
            sources.append(path)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz", "scene_model.mjb"):
            path = str((drive / "vehicle" / name).relative_to(ROOT))
            assert inherited.setdefault(path, anchor_index[path]) == anchor_index[path]
        assert base.read(ZERO / key / "PUBLIC_STRIP.json") == STRIP
        assert binder.digest(record, ZERO / key / "PUBLIC_MAP.json") == grid_info["source_sha256"]
        sources.extend((reference_proof, anchor_proof))
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    registration = OUT / "ASSIGNMENTS.json"
    record.save(registration, record.transport.encoded({"layout": LAYOUT, "motion_block_cap": 2100, "arms": ARMS}))
    sources = list(dict.fromkeys([*sources, once, registration]))
    freeze(base, record, sources, "Freeze the prespecified east transfer, native solvers and ten matched slots", frozen, inherited)
    states = {label: {"phase": phase, "method": method, "classification": "unexecuted"}
              for label, (phase, method) in ARMS.items()}
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for label in ARMS:
        if time.monotonic() + PHYSICAL_SECONDS + 180 > deadline:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            child = helper.invoke(base, label, "capture", PHYSICAL_SECONDS)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "RECONSTRUCTED_DECISIONS.jsonl", "SOURCE_MANIFEST.json")
                  if (drive / name).is_file()]
        receipt = helper.publish(base, label, scope, [*sources, frozen, owner, child, *extras])
        publications.append(receipt)
        state = states[label]
        state["release_id"] = base.read(receipt)["release_id"]
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            state.update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (result, *(drive / name for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        state.update(base.read(result))
        if state["classification"] == "technical_censor":
            break

    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"layout": LAYOUT, "anchor": "natural_reset_2200", "motion_block_cap": 2100,
                  "four_method_assignments": 8, "additional_rpccr_ablation_assignments": 2, "arms": states}))
    receipt = helper.publish(base, "summary", result.parent.parent, [once, frozen, owner, registration, *publications])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
