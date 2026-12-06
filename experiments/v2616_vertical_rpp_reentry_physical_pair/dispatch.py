"""Bind and run the two bounded physical RPP re-entry arms."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2616-vertical-rpp-reentry-physical-pair"
PARENT = RUNS / "v2613_vertical_rpp_signed_brake_physical"
ROOT_DRIVE = PARENT / "drive"
GEOMETRY = RUNS / "v2614_vertical_measured_reentry_route"
COMMON = RUNS / "v2580_vertical_reserved_route_dynamic_transfer/horizontal_west_limit"
SCREEN = RUNS / "v2615_vertical_rpp_reentry_native_pair"
LABELS = ("original", "rebuilt")
PRIOR_END, MOTION, STOP, FORECAST = 18915, 400, 2200, 3400
METHOD = "WEST-RPP-REENTRY"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARENT, GEOMETRY, SCREEN):
        assert (scope / "QUEUE.once").is_file()
        verify_closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    original = helper.receipt("phase-v2613-vertical-rpp-signed-brake-physical-physical")
    common_route = helper.receipt("phase-v2580-vertical-reserved-route-dynamic-transfer-horizontal-west-limit")
    geometry = helper.receipt("phase-v2614-vertical-measured-reentry-route-readout")
    reports = [ROOT_DRIVE / (name + ".json") for name in (
        "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    assert all(base.read(path)["passed"] for path in reports)
    assert base.read(reports[0])["physical_steps"] == PRIOR_END
    qualification = helper.receipt("phase-v2615-vertical-rpp-reentry-native-pair-readout")
    manifest = SCREEN / "SOURCE_READBACK.json"
    screened = SCREEN / "drive/RESULT.json"
    arms = base.read(screened)["routes"]
    assert max(set(arms["original"]["eligible_durations"]) & set(arms["rebuilt"]["eligible_durations"])) == MOTION
    rebuilt = GEOMETRY / "drive/RESULT.json"
    assert base.read(rebuilt)["forward_search"]["status"] == "PLANNED_FULL_POSE"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    for receipt, paths in ((original, reports), (geometry, [rebuilt]), (common_route, [COMMON / "TASK.json"]),
                           (qualification, [manifest, screened])):
        sources.extend((receipt, *paths))
        for path in paths:
            binder.bound_git(base, path, receipt)

    indexed = indexer.indexed_members(base, original, token)
    inherited = base.read(manifest)["files"]
    for filename in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                     "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
        relative = str((ROOT_DRIVE / "vehicle" / filename).relative_to(ROOT))
        inherited[relative] = indexed[relative]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    original_api = record.transport.api

    def retry_blob_read(route, *, value=None):
        for attempt in range(4):
            try:
                return original_api(route, value=value)
            except RuntimeError as error:
                retryable = any(code in str(error) for code in ("EOF", "HTTP 502", "HTTP 503", "HTTP 504"))
                if value is not None or "/git/blobs/" not in route or attempt == 3 or not retryable:
                    raise
                time.sleep(2 ** attempt)

    sources = sorted(set(sources + [once]))
    record.transport.api = retry_blob_read
    try:
        freeze(base, record, sources, "Freeze both physical RPP route arms at the same measured stop", remote, inherited)
    finally:
        record.transport.api = original_api

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {name: {"classification": "unexecuted"} for name in LABELS}
    receipts = []
    for name in LABELS:
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, name, "capture", 1800)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / name
        drive = scope / "drive"
        extras = [drive / filename for filename in ("DEPARTURE_DECISION.json", "SOURCE_MANIFEST.json", "CAUSAL_AUDIT.json")
                  if (drive / filename).is_file()]
        receipt = helper.publish(base, name + "-physical", scope,
                                 [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
        receipts.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            states[name] = {"classification": "technical_censor", "failure": base.read(failure)}
            break
        for path in (result, *(drive / (audit + ".json") for audit in (
                "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        states[name] = base.read(result)
        if states[name]["classification"] == "technical_censor":
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": states, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [once, remote, *receipts])
    binder.bound_git(base, summary, receipt)



if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
