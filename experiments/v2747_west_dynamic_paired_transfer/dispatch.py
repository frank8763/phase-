"""Admit both west phases and execute the frozen ten-arm transfer."""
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
ZERO = RUNS / "v2738_supplemental_dynamic_zero"
STATIONARY = RUNS / "v2742_supplemental_stationary_dispatch_recovery"
REFERENCE = RUNS / "v2745_supplemental_moving_audit_recovery"
MOVING = RUNS / "v2710_north_dynamic_moving_reference"
STATIONARY_WAVE = "phase-v2742-supplemental-stationary-dispatch-recovery"
REFERENCE_WAVE = "phase-v2745-supplemental-moving-audit-recovery"
PRECEDING = RUNS / "v2746_south_dynamic_paired_transfer"
PRECEDING_WAVE = "phase-v2746-south-dynamic-paired-transfer"
WAVE = "phase-v2747-west-dynamic-paired-transfer"
LAYOUT = "west_opening_negative_offset"
PHASES = tuple(f"{LAYOUT}_{phase}_axis_limit" for phase in ("positive", "negative"))
ROOT_TICKS = dict.fromkeys(PHASES, 2200)
ANCHORS = {key: STATIONARY / key / "REFERENCE/drive" for key in PHASES}
STRIP = {"lo_xy": [-1.87, -5.], "hi_xy": [-1.23, 5.]}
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
    wait_deadline = time.monotonic() + 59500
    ctl = ["systemctl", "--user"]
    while any(subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0
              for unit in (REFERENCE_WAVE, PRECEDING_WAVE, WAVE + "-grid")):
        assert time.monotonic() < wait_deadline
        time.sleep(8)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    close(REFERENCE)
    close(STATIONARY)
    close(PRECEDING)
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

    preceding_summary = PRECEDING / "SUMMARY/drive/RESULT.json"
    preceding_receipt = helper.receipt(PRECEDING_WAVE + "-summary")
    prior = verify(preceding_summary, preceding_receipt, indexer.indexed_members(base, preceding_receipt, token))
    assert not any(row["classification"] == "technical_censor" for row in prior["arms"].values())
    grid = GRID / "drive/PUBLIC_STATIC_GRID.json"
    grid_info = base.read(grid)
    assert len(grid_info["data"]) == 57600
    grid_console = OUT / "GRID.console"
    with grid_console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", WAVE + "-grid", "--no-pager", "-o", "cat"], stdout=stream, check=True)
    assert "Verified 57600 cells" in grid_console.read_text()
    assert grid_info["source"] == str((ZERO / PHASES[0] / "PUBLIC_MAP.json").relative_to(ROOT))
    moving_summary, moving_source = (REFERENCE / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    moving_receipt = helper.receipt(REFERENCE_WAVE + "-summary")
    moving_index = indexer.indexed_members(base, moving_receipt, token)
    ledger = verify(moving_summary, moving_receipt, moving_index)["conditions"]
    inherited = dict(verify(moving_source, moving_receipt, moving_index)["files"])
    ready = all(ledger[key].get("passed") and ledger[key]["classification"] in (
        "strict_arrival", "safety_refusal", "other_nonarrival") for key in PHASES)

    east_source = RUNS / "v2734_east_dynamic_paired_transfer/SOURCE_READBACK.json"
    east_receipt = helper.receipt("phase-v2734-east-dynamic-paired-transfer-summary")
    binder.bound_git(base, east_source, east_receipt)
    solver_inputs = {"runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json",
                     "runs/v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py"}
    for name, digest in base.read(east_source)["files"].items():
        if name.startswith(("experiments/", "runtime/")) or Path(name).suffix == ".so" or name in solver_inputs:
            assert inherited.setdefault(name, digest) == digest, name
    assert solver_inputs <= inherited.keys()
    plan = OUT / "ASSIGNMENTS.json"
    assert base.read(plan) == {"layout": LAYOUT, "motion_block_cap": 2100, "arms": {key: list(arm) for key, arm in ARMS.items()}}
    sources = [grid, grid_console, OUT / "GRID.once", plan, preceding_summary, preceding_receipt, east_source, east_receipt, moving_summary, moving_source, moving_receipt,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "grid.py", "run.py", "audit.py")),
               *(EXP / name for name in ("v1331_common_static_map/PUBLIC_STATIC_GRID.json",
                   "v2643_staggered_common_public_grid/screen.py", "v2719_north_mid_commitment/run.py",
                   "v2746_south_dynamic_paired_transfer/grid.py", "v2734_east_dynamic_paired_transfer/axis.py",
                   "v2719_north_mid_commitment/audit.py", "v2710_north_dynamic_moving_reference/audit.py",
                   "v2706_north_dynamic_native_zero/scene.py"))]
    if ready:
        for key in PHASES:
            label = key.replace("_", "-")
            suffix = "saved-audit" if ledger[key]["original_classification"] == "technical_censor" else "physical"
            receipts = (helper.receipt(f"{REFERENCE_WAVE}-{label}-{suffix}"),
                        helper.receipt(f"{STATIONARY_WAVE}-{label}-full-stop"))
            assert ledger[key]["release_id"] == base.read(receipts[0])["release_id"]
            for scope, receipt in zip((REFERENCE / key / "drive", ANCHORS[key]), receipts, strict=True):
                index = indexer.indexed_members(base, receipt, token)
                for name in ("RESULT.json", *AUDITS):
                    path = scope / name
                    assert verify(path, receipt, index)["passed"]
                    sources.append(path)
                sources.append(receipt)
            for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz",
                         "CONTACTS.json.gz", "scene_model.mjb"):
                relative = str((ANCHORS[key] / "vehicle" / name).relative_to(ROOT))
                assert inherited.setdefault(relative, index[relative]) == index[relative]
            assert base.read(ZERO / key / "PUBLIC_STRIP.json") == STRIP
            assert binder.digest(record, ZERO / key / "PUBLIC_MAP.json") == grid_info["source_sha256"]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Freeze the west layout, original solver work domains and ten matched assignments", frozen, inherited)
    states = {label: {"phase": key, "method": method, "classification": "unexecuted"} for label, (key, method) in ARMS.items()}
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for label in ARMS if ready else ():
        if time.monotonic() + PHYSICAL_SECONDS + 180 > deadline:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", PHYSICAL_SECONDS)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "RECONSTRUCTED_DECISIONS.jsonl",
                  "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        receipt = helper.publish(base, label, scope, [*sources, frozen, owner, console, *extras])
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
                 "reference_pair_admitted": ready, "four_method_assignments": 8, "additional_rpccr_ablation_assignments": 2,
                 "arms": states}))
    receipt = helper.publish(base, "summary", result.parent.parent, [once, frozen, owner, plan, grid, *publications])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
