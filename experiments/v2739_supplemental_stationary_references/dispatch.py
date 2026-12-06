"""Create stationary anchors only for layouts with two audited resets."""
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
PRIOR = RUNS / "v2738_supplemental_dynamic_zero"
PRIOR_WAVE = "phase-v2738-supplemental-dynamic-zero"
WAVE = "phase-v2739-supplemental-stationary-references"
LAYOUTS = ("south_opening_positive_offset", "west_opening_negative_offset", "north_opening_positive_offset")
PAIRS = {layout: tuple(f"{layout}_{sign}_axis_limit" for sign in ("positive", "negative")) for layout in LAYOUTS}
KEYS = tuple(key for pair in PAIRS.values() for key in pair)
STOP = 2200
STRIP = (-5., 5.)  # Declared for the archived verifier, then bound to the actual per-slot strip.


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PRIOR / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", PRIOR_WAVE]).returncode:
            assert (PRIOR / "QUEUE_EXIT").is_file(), "Supplemental zero-state wave lacks an owned terminal record"
            break
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    deadline = time.monotonic() + 5400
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
    summary, prior_source = (PRIOR / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    summary_receipt = helper.receipt(PRIOR_WAVE + "-summary")
    index = indexer.indexed_members(base, summary_receipt, token)
    for path in (summary, prior_source):
        proof = binder.bound_git(base, path, summary_receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
    ledger = base.read(summary)["conditions"]
    assert set(ledger) == set(KEYS)
    slots = [key for pair in PAIRS.values() if all(ledger[key]["qualification"] == "admitted" for key in pair) for key in pair]
    inherited = dict(base.read(prior_source)["files"])
    sources = [summary, prior_source, summary_receipt, PRIOR / "QUEUE_EXIT", PRIOR / "OWNED_CHILD",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")),
               *(EXP / name for name in ("v2732_east_dynamic_stationary_reference/run.py",
                   "v2732_east_dynamic_stationary_reference/audit.py", "v2708_north_stationary_full_stop/audit_stop.py",
                   "v2281_strong_common_comparison/qualify_capability.py", "v2281_strong_common_comparison/independent_audit.py",
                   "v2352_online_entry_trace_validation/screen.py", "v2385_shifted_certificates_attribution/screen.py"))]
    for key in slots:
        scope = PRIOR / key
        drive = scope / "REFERENCE/drive"
        receipt = helper.receipt(f"{PRIOR_WAVE}-{key.replace('_', '-')}-native-zero")
        index = indexer.indexed_members(base, receipt, token)
        proof = binder.bound_git(base, drive / "RESULT.json", receipt)
        assert proof["release_id"] == ledger[key]["release_id"]
        result = base.read(drive / "RESULT.json")
        assert result["passed"] and result["new_physical_steps"] == 0 and result["full_stop"]["stop_native"] == STOP
        sources.extend((receipt, drive / "RESULT.json"))
        for path in (*(scope / name for name in ("TASK.json", "PUBLIC_MAP.json", "PUBLIC_STRIP.json")),
                     *(drive / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"))):
            name = str(path.relative_to(ROOT))
            assert inherited.setdefault(name, index[name]) == index[name]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Freeze matched stationary anchors on the supplemental layouts", frozen, inherited)
    states = {key: {"qualification": "unexecuted", "native_zero": ledger[key]["qualification"],
                    "layout": ledger[key]["layout"], "new_physical_steps": 0} for key in KEYS}
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for key in slots:
        if time.monotonic() + 500 > deadline:
            break
        label = key.replace("_", "-")
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 360)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / key / "REFERENCE"
        drive = scope / "drive"
        extras = [drive / name for name in ("STOP_AUTHORITY.json", "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-full-stop", scope, [*sources, frozen, owner, console, *extras])
        publications.append(receipt)
        state = states[key]
        state["release_id"] = base.read(receipt)["release_id"]
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            state.update(qualification="technical_censor", new_physical_steps=base.read(failure).get("physical_steps"))
            break
        for path in (result, *(drive / name for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"))):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        state.update(base.read(result))

    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"conditions": states, "new_formal_outcomes": 0}))
    receipt = helper.publish(base, "summary", result.parent.parent, [*sources, frozen, owner, *publications])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
