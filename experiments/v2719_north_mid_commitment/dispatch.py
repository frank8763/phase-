"""Bind the audited prefixes and archive all registered north comparison slots."""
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
PRIOR = RUNS / "v2711_north_paired_methods"
MOVING = RUNS / "v2710_north_dynamic_moving_reference"
ZERO = RUNS / "v2706_north_dynamic_native_zero"
STATIC = RUNS / "v2678_prospective_static_four_methods"
WAVE = "phase-v2719-north-mid-commitment"
SHORT = RUNS / "v2716_north_matched_shorter_commitment"
SHORT_WAVE = "phase-v2716-north-matched-shorter-commitment"
PARENT_WAVE = "phase-v2711-north-paired-methods"
MOVING_WAVE = "phase-v2710-north-dynamic-moving-reference"
STATIC_WAVE = "phase-v2678-prospective-static-four-methods"
PHASES = ("horizontal_east_limit", "horizontal_west_limit")
ROOT_TICKS = dict.fromkeys(PHASES, 2200)
ANCHORS = {
    PHASES[0]: RUNS / "v2708_north_stationary_full_stop" / PHASES[0] / "REFERENCE/drive",
    PHASES[1]: RUNS / "v2709_north_stop_audit_continuation" / PHASES[1] / "REFERENCE/drive",
}
TAPE_TAGS = {
    PHASES[0]: "phase-v2708-north-stationary-full-stop-horizontal-east-limit-full-stop",
    PHASES[1]: "phase-v2709-north-stop-audit-continuation-west-full-stop",
}
STRIP = (1.00, 1.64)
ARMS = {
    f"{key.removeprefix('horizontal_').removesuffix('_limit')}-{method.lower()}": (key, method)
    for methods in (("RP-CCR", "RP-CCR-AXIS"), ("RPP",), ("DWA",), ("MPPI",))
    for key in PHASES for method in methods
}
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
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    closed = helper.load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    record = base.record
    original_api = base.transport_api

    def retry_blob_read(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except subprocess.TimeoutExpired:
                if value is not None or "/git/blobs/" not in route or attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    base.transport_api = record.transport.api = retry_blob_read
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    upstream = (
        ("v2714_north_dwa_reserve_diagnosis", "phase-v2714-north-dwa-reserve-diagnosis"),
        ("v2715_north_axis_reserve_diagnosis", "phase-v2715-north-axis-reserve-diagnosis"),
    )
    for name, unit in upstream:
        while subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0:
            time.sleep(8)
        closed(RUNS / name)
    for unit in (SHORT_WAVE, "phase-v2717-north-shorter-claim-readout", "phase-v2718-north-admission-paper"):
        while subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0:
            time.sleep(8)
    closed(SHORT)
    deadline = time.monotonic() + 30000
    for scope, unit in ((PRIOR, PARENT_WAVE), (MOVING, MOVING_WAVE), (STATIC, STATIC_WAVE)):
        closed(scope)
        assert (scope / "QUEUE.once").is_file()
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode != 0

    source = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    source += [PRIOR / name for name in ("QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD")]
    for name, unit in upstream:
        result = RUNS / name / "drive/RESULT.json"
        receipt = helper.receipt(unit + "-readout")
        binder.bound_git(base, result, receipt)
        assert base.read(result)["completed"]
        source.extend((result, receipt))
    previous = RUNS / "v2712_north_paired_reset_departure/SUMMARY/drive/RESULT.json"
    previous_proof = helper.receipt("phase-v2712-north-paired-reset-departure-summary")
    binder.bound_git(base, previous, previous_proof)
    assert base.read(previous)["arms"]["east-rp-ccr-axis"]["classification"] == "technical_censor"
    source.extend((previous, previous_proof))
    short_receipt = helper.receipt(SHORT_WAVE + "-summary")
    short_result = SHORT / "SUMMARY/drive/RESULT.json"
    short_source = SHORT / "SOURCE_READBACK.json"
    for path in (short_result, short_source, SHORT / "ASSIGNMENTS.json"):
        binder.bound_git(base, path, short_receipt)
    outcomes = base.read(short_result)["arms"]
    assert set(outcomes) == set(ARMS)
    assert all(row["classification"] in ("safety_refusal", "other_nonarrival") and row["passed"]
               for row in outcomes.values())
    source.extend((short_receipt, short_result, short_source, SHORT / "ASSIGNMENTS.json", SHORT / "QUEUE_EXIT"))
    inherited = dict(base.read(short_source)["files"])
    for scope, tag in ((PRIOR, PARENT_WAVE), (MOVING, MOVING_WAVE), (STATIC, STATIC_WAVE)):
        receipt = helper.receipt(tag + "-summary")
        manifest = scope / "SOURCE_READBACK.json"
        summary = scope / "SUMMARY/drive/RESULT.json"
        for path in (manifest, summary):
            binder.bound_git(base, path, receipt)
        source.extend((manifest, summary, receipt))
        for name, sha in base.read(manifest)["files"].items():
            if scope != STATIC or name.startswith(("experiments/", "runtime/")) or Path(name).suffix == ".so":
                assert inherited.setdefault(name, sha) == sha, name
    static_manifest = base.read(STATIC / "SOURCE_READBACK.json")["files"]
    for path in (
        STATIC / "grid/drive/PUBLIC_STATIC_GRID.json",
        RUNS / "v1806_dwa_common_phase/REFERENCE_CONFIG.json",
        RUNS / "v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py",
    ):
        relative = str(path.relative_to(ROOT))
        inherited[relative] = static_manifest[relative]

    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    failed_pair = base.read(PRIOR / "SUMMARY/drive/RESULT.json")["arms"]["east-rp-ccr"]
    assert failed_pair["classification"] == "safety_refusal" and failed_pair["solver_calls"] == 0
    recovery = RUNS / "v2709_north_stop_audit_continuation"
    east_audit = recovery / PHASES[0] / "REAUDIT/drive/RESULT.json"
    east_audit_receipt = helper.receipt("phase-v2709-north-stop-audit-continuation-east-audit")
    binder.bound_git(base, east_audit, east_audit_receipt)
    assert base.read(east_audit)["observed_qualification"] == "admitted"
    source.extend((east_audit, east_audit_receipt))
    for key, drive in ANCHORS.items():
        receipt = helper.receipt(TAPE_TAGS[key])
        reports = [drive / "REPLAY.json", drive / "INDEPENDENT_AUDIT.json"]
        if key != PHASES[0]:
            reports.extend((drive / "RESULT.json", drive / "TRAJECTORY_AUDIT.json"))
        for path in reports:
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        assert base.read(reports[0])["replay_native"] == ROOT_TICKS[key]
        source.extend((receipt, *reports, ZERO / key / "TASK.json", ZERO / key / "PUBLIC_MAP.json"))
        index = indexer.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                     "SENSORS.json.gz", "CONTACTS.json.gz", "scene_model.mjb"):
            path = str((drive / "vehicle" / name).relative_to(ROOT))
            assert inherited.setdefault(path, index[path]) == index[path], path
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source.append(once)
    registration = OUT / "ASSIGNMENTS.json"
    record.save(registration, record.transport.encoded({"layout": "north_shifted_west_opening", "motion_block_cap": 2100, "arms": ARMS}))
    source.append(registration)
    frozen = OUT / "SOURCE_READBACK.json"
    freeze(base, record, source, "Freeze north methods and RP-CCR ablations under 2100-step commitment", frozen, inherited)
    states = {label: {"phase": phase, "method": method, "classification": "unexecuted"}
              for label, (phase, method) in ARMS.items()}
    receipts = []
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for label in ARMS:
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
        extra = [drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl") if (drive / name).is_file()]
        receipt = helper.publish(base, label, scope, [*source, frozen, console, *extra])
        receipts.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            states[label].update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (result, *(drive / name for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        states[label] = {**base.read(result), "release_id": base.read(receipt)["release_id"]}

    output = OUT / "SUMMARY"
    (output / "drive").mkdir(parents=True)
    result = output / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "layout": "north_shifted_west_opening", "anchor": "natural_reset_2200", "motion_block_cap": 2100, "four_method_assignments": 8,
        "additional_rpccr_ablation_assignments": 2, "arms": states,
    }))
    owner = OUT / "OWNED_CHILD"
    receipt = helper.publish(base, "summary", output, [once, frozen, registration, *receipts,
                            *([owner] if owner.is_file() else [])])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
