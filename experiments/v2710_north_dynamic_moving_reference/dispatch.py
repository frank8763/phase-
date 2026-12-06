"""Dispatch the matched north moving-reference wave from the audited stop tapes."""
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
PRIOR = RUNS / "v2706_north_dynamic_native_zero"
QUALIFIED = RUNS / "v2709_north_stop_audit_continuation"
STATIC = RUNS / "v2326_global_static_bound_allocator"
WAVE = "phase-v2710-north-dynamic-moving-reference"
PARENT_WAVE = "phase-v2709-north-stop-audit-continuation"
EAST, WEST = "horizontal_east_limit", "horizontal_west_limit"
KEYS = (EAST, WEST)
STRIP = (1.00, 1.64)
TRACE = {
    EAST: RUNS / "v2708_north_stationary_full_stop" / EAST / "REFERENCE/drive",
    WEST: QUALIFIED / WEST / "REFERENCE/drive",
}
REQUESTS = (RUNS / "v2674_prospective_braked_reference_screen/north_shifted_west_opening"
            / "PREDICTION/drive/SIGNED_REQUESTS.json")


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
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(QUALIFIED)
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT_WAVE]).returncode != 0
    assert (QUALIFIED / "QUEUE.once").is_file()
    summary = QUALIFIED / "SUMMARY/drive/RESULT.json"
    summary_receipt = helper.receipt(PARENT_WAVE + "-summary")
    binder.bound_git(base, summary, summary_receipt)
    states = base.read(summary)["conditions"]
    assert states[EAST]["supplemental_audit"] == states[WEST]["continuation"] == "admitted"
    source = [summary, summary_receipt, QUALIFIED / "QUEUE.once",
              QUALIFIED / "QUEUE_EXIT", QUALIFIED / "OWNED_CHILD"]
    source += [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    route_receipt = helper.receipt("phase-v2674-prospective-braked-reference-screen-north-shifted-west-opening-prediction")
    route_terminal = REQUESTS.parent / "RESULT.json"
    for path in (REQUESTS, route_terminal):
        binder.bound_git(base, path, route_receipt)
    assert base.read(route_terminal)["selected"]["moving_native"] == 12800
    source.extend((REQUESTS, route_terminal, route_receipt))

    east_audit = QUALIFIED / EAST / "REAUDIT/drive/RESULT.json"
    east_receipt = helper.receipt(PARENT_WAVE + "-east-audit")
    west_receipt = helper.receipt(PARENT_WAVE + "-west-full-stop")
    for path, receipt in ((east_audit, east_receipt), (TRACE[WEST] / "RESULT.json", west_receipt)):
        binder.bound_git(base, path, receipt)
        assert base.read(path)["passed"]
        source.extend((path, receipt))
    tape_receipts = {
        EAST: helper.receipt("phase-v2708-north-stationary-full-stop-horizontal-east-limit-full-stop"),
        WEST: west_receipt,
    }
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    inherited = dict(base.read(QUALIFIED / "SOURCE_READBACK.json")["files"])
    for key in KEYS:
        tape_receipt = tape_receipts[key]
        archived = indexer.indexed_members(base, tape_receipt, token)
        source.append(tape_receipt)
        zero_receipt = helper.receipt(f"phase-v2706-north-dynamic-native-zero-{key.replace('_', '-')}-native-zero")
        terminal = PRIOR / key / "REFERENCE/drive/RESULT.json"
        binder.bound_git(base, terminal, zero_receipt)
        source.extend((terminal, zero_receipt, PRIOR / key / "TASK.json", PRIOR / key / "PUBLIC_MAP.json"))
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz"):
            path = TRACE[key] / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert inherited.setdefault(relative, archived[relative]) == archived[relative], relative
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source.append(once)
    frozen = OUT / "SOURCE_READBACK.json"
    freeze(base, record, source, "Freeze two north moving references with a common causal departure", frozen, inherited)

    outcomes = {key: {"classification": "unexecuted", "physical_steps": 0} for key in KEYS}
    publications = []
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        for key in KEYS:
            label = key.replace("_", "-")
            console = helper.invoke(base, label, "capture", 3600)
            scope = OUT / key
            drive = scope / "drive"
            extra = [p for p in (drive / "REFERENCE_CERTIFICATES.jsonl",) if p.is_file()]
            receipt = helper.publish(base, label, scope, [*source, frozen, console, *extra])
            publications.append(receipt)
            result = drive / "RESULT.json"
            if not result.is_file():
                failure = drive / "FAILURE.json"
                outcomes[key] = {"classification": "technical_censor",
                                 "physical_steps": base.read(failure).get("physical_steps")}
                break
            binder.bound_git(base, result, receipt)
            row = base.read(result)
            outcomes[key] = row
            for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
                artifact = drive / f"{name}.json"
                binder.bound_git(base, artifact, receipt)
                assert base.read(artifact)["passed"]
            if row["classification"] == "technical_censor":
                break
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    scope = OUT / "SUMMARY"
    (scope / "drive").mkdir(parents=True)
    result = scope / "drive/RESULT.json"
    record.save(result, record.transport.encoded({"conditions": outcomes, "new_formal_outcomes": 0}))
    receipt = helper.publish(base, "summary", scope, [*source, frozen, OUT / "OWNED_CHILD", *publications])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
