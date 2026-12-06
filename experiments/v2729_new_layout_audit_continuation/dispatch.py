"""Bind and re-audit the original tape, then resume only untouched slots."""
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
ORIGINAL = RUNS / "v2728_new_layout_physical_references"
QUALIFICATION = RUNS / "v2727_new_layout_native_qualification"
LEGACY = EXP / "v2675_prospective_braked_reference_physical"
PARENT = "phase-v2728-new-layout-physical-references"
WAVE = "phase-v2729-new-layout-audit-continuation"
SOUTH = "south_opening_positive_offset"
CUTOFF = 1796607847
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (ORIGINAL / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT]).returncode:
            assert (ORIGINAL / "QUEUE_EXIT").is_file(), "The original wave lacks a terminal record"
            break
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(ORIGINAL)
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

    summary, input_proof = ORIGINAL / "SUMMARY/drive/RESULT.json", ORIGINAL / "SOURCE_READBACK.json"
    ledger = helper.receipt(PARENT + "-summary")
    for path in (summary, input_proof):
        binder.bound_git(base, path, ledger)
    registered = EXP / "v2726_phase_new_layout_geometry/REGISTRATION.json"
    layouts = [case["id"] for case in base.read(registered)["cases"]]
    old = base.read(summary)["layouts"]
    assert layouts[0] == SOUTH and set(old) == set(layouts) and len(old) == 4
    assert old[SOUTH]["classification"] == "technical_censor" and old[SOUTH]["failure"]["physical_steps"] == 14210
    assert all(old[key]["classification"] == "unexecuted" and old[key]["qualification"] == "admitted" for key in layouts[1:])

    receipt = helper.receipt(f"{PARENT}-{SOUTH.replace('_', '-')}-physical")
    drive = ORIGINAL / SOUTH / "drive"
    inherited = dict(base.read(input_proof)["files"])
    sources = [summary, input_proof, ledger, receipt, ORIGINAL / "QUEUE_EXIT", ORIGINAL / "OWNED_CHILD",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    indexed = indexer.indexed_members(base, receipt, token)
    for name in ("FAILURE.json", "CAPABILITY_SUMMARY.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "SIGNED_BLOCKS.jsonl"):
        path = drive / name
        proof = binder.bound_git(base, path, receipt)
        key = str(path.relative_to(ROOT))
        assert indexed[key] == proof["git_readback"]["files"][key]
        sources.append(path)
    for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SENSORS.json.gz", "CONTACTS.json.gz", "BODY_COMMANDS.json"):
        key = str((drive / "vehicle" / name).relative_to(ROOT))
        inherited[key] = indexed[key]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, remote, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    freeze(base, record, [*sources, once], "Freeze saved south audit recovery and untouched static references", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {key: {"original_classification": old[key]["classification"], "classification": "unexecuted"} for key in layouts}
    publications = []
    for key, state in states.items():
        recover = key == SOUTH
        bound = 600 if recover else 2400
        if time.time() + bound + 300 > CUTOFF:
            break
        label, scope = key.replace("_", "-"), OUT / key
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "recover" if recover else "capture", bound)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        drive = scope / "drive"
        extras = [drive / name for name in ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json", "SOURCE_MANIFEST.json")
                  if (drive / name).is_file()]
        publication = helper.publish(base, label + ("-saved-audit" if recover else "-physical"), scope,
                                     [*sources, once, remote, console, owner, *extras])
        publications.append(publication)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, publication)
            state.update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (result, *(drive / f"{name}.json" for name in (AUDITS[2:] if recover else AUDITS))):
            binder.bound_git(base, path, publication)
            assert base.read(path)["passed"]
        state.update(base.read(result), release_id=base.read(publication)["release_id"])

    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"layouts": states, "new_formal_method_assignments": 0}))
    publication = helper.publish(base, "summary", result.parent.parent, [*sources, once, remote, owner, *publications])
    binder.bound_git(base, result, publication)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
