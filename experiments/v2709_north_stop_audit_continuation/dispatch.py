"""Archive the recovered east audit and the independent west stop continuation."""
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
FAILED = RUNS / "v2708_north_stationary_full_stop"
CODE = EXP / FAILED.name
PRIOR = RUNS / "v2706_north_dynamic_native_zero"
WAVE = "phase-v2709-north-stop-audit-continuation"
FAILED_WAVE = "phase-v2708-north-stationary-full-stop"
EAST, WEST = "horizontal_east_limit", "horizontal_west_limit"
KEYS = (EAST, WEST)
STOP, STRIP = 2200, (1.00, 1.64)
EAST_DRIVE = FAILED / EAST / "REFERENCE/drive"
ASSETS = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")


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
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(FAILED)
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", FAILED_WAVE]).returncode != 0
    assert (FAILED / "QUEUE.once").is_file()
    original_summary = FAILED / "SUMMARY/drive/RESULT.json"
    summary_receipt = helper.receipt(FAILED_WAVE + "-summary")
    binder.bound_git(base, original_summary, summary_receipt)
    original = base.read(original_summary)["conditions"]
    assert original[EAST]["qualification"] == "technical_censor" and original[EAST]["new_physical_steps"] == STOP
    assert original[WEST] == {"qualification": "unexecuted", "new_physical_steps": 0}
    assert not (FAILED / WEST).exists()
    console = FAILED / "horizontal-east-limit-measure.console"
    assert "module 'run' has no attribute 'drive'" in console.read_text()

    receipt = helper.receipt(FAILED_WAVE + "-horizontal-east-limit-full-stop")
    original_source = FAILED / "SOURCE_READBACK.json"
    anchors = [EAST_DRIVE / name for name in (
        "FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAPABILITY_SUMMARY.json", "STOP_AUTHORITY.json")]
    for path in [original_source, console, *anchors]:
        binder.bound_git(base, path, receipt)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    archived = indexer.indexed_members(base, receipt, token)
    inherited = dict(base.read(original_source)["files"])
    for path in [*anchors, *(EAST_DRIVE / "vehicle" / name for name in ASSETS)]:
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, archived[name]) == archived[name], name
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, receipt, summary_receipt, original_summary, original_source, console, *anchors]
    source += [FAILED / name for name in ("QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD")]
    source += [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit_stop.py")]
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, source, "Freeze the north stop audit import recovery and unused west arm", remote, inherited)
    states = {EAST: {"original": "technical_censor", "supplemental_audit": "unexecuted"},
              WEST: {"original": "unexecuted", "continuation": "unexecuted", "new_physical_steps": 0}}
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    outputs = []
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "horizontal-east-limit", "audit", 120)
        east = OUT / EAST / "REAUDIT"
        east_receipt = helper.publish(base, "east-audit", east, [*source, remote, console])
        outputs.append(east_receipt)
        result = east / "drive/RESULT.json"
        if result.is_file():
            for artifact in (result, east / "drive/TRAJECTORY_AUDIT.json"):
                binder.bound_git(base, artifact, east_receipt)
                assert base.read(artifact)["passed"]
            states[EAST]["supplemental_audit"] = "admitted"
            console = helper.invoke(base, "horizontal-west-limit", "measure", 360)
            west = OUT / WEST / "REFERENCE"
            drive = west / "drive"
            authority = drive / "STOP_AUTHORITY.json"
            extra = [authority] if authority.is_file() else []
            west_receipt = helper.publish(base, "west-full-stop", west, [*source, remote, east_receipt, console, *extra])
            outputs.append(west_receipt)
            terminal = drive / "RESULT.json"
            if terminal.is_file():
                binder.bound_git(base, terminal, west_receipt)
                row = base.read(terminal)
                if row["passed"]:
                    for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
                        binder.bound_git(base, drive / name, west_receipt)
                        assert base.read(drive / name)["passed"]
                states[WEST].update(continuation=row["qualification"], new_physical_steps=row["new_physical_steps"])
            else:
                failure = drive / "FAILURE.json"
                binder.bound_git(base, failure, west_receipt)
                states[WEST].update(continuation="technical_censor", new_physical_steps=base.read(failure).get("physical_steps"))
        else:
            states[EAST]["supplemental_audit"] = "technical_censor"
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    result = summary / "drive/RESULT.json"
    record.save(result, record.transport.encoded({"conditions": states, "new_formal_outcomes": 0}))
    summary_receipt = helper.publish(base, "summary", summary, [*source, remote, OUT / "OWNED_CHILD", *outputs])
    binder.bound_git(base, result, summary_receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
