"""Dispatch the prospectively qualified physical references once."""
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
LEGACY = EXP / "v2675_prospective_braked_reference_physical"
QUALIFICATION = RUNS / "v2727_new_layout_native_qualification"
PARENT = "phase-v2727-new-layout-native-qualification"
WAVE = "phase-v2728-new-layout-physical-references"
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 32400
    while not (QUALIFICATION / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT]).returncode:
            assert (QUALIFICATION / "QUEUE_EXIT").is_file(), "Qualification has no owner or terminal state"
            break
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(QUALIFICATION)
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

    summary = QUALIFICATION / "SUMMARY/drive/RESULT.json"
    input_proof = QUALIFICATION / "SOURCE_READBACK.json"
    qualifier = helper.receipt(PARENT + "-summary")
    indexed_summary = indexer.indexed_members(base, qualifier, token)
    for path in (summary, input_proof):
        proof = binder.bound_git(base, path, qualifier)
        name = str(path.relative_to(ROOT))
        assert indexed_summary[name] == proof["git_readback"]["files"][name]
    registration = EXP / "v2726_phase_new_layout_geometry/REGISTRATION.json"
    registered = [case["id"] for case in base.read(registration)["cases"]]
    planned = base.read(summary)["layouts"]
    assert len(registered) == 4 and set(registered) == set(planned)
    inherited = dict(base.read(input_proof)["files"])
    sources = [summary, input_proof, qualifier, registration,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")),
               LEGACY / "run.py"]
    states = {key: {"classification": "unexecuted", "qualification": planned[key]["prediction"]}
              for key in registered}
    for key, state in states.items():
        if state["qualification"] != "admitted":
            continue
        assert planned[key]["native_zero"] == "admitted"
        label = key.replace("_", "-")
        scope = QUALIFICATION / key
        drive = scope / "PREDICTION/drive"
        received = helper.receipt(f"{PARENT}-{label}-prediction")
        zero_receipt = helper.receipt(f"{PARENT}-{label}-native-zero")
        indexed = indexer.indexed_members(base, received, token)
        for path in (drive / "RESULT.json", drive / "SIGNED_REQUESTS.json", scope / "ZERO_INPUTS.json"):
            proof = binder.bound_git(base, path, received)
            name = str(path.relative_to(ROOT))
            assert indexed[name] == proof["git_readback"]["files"][name]
            sources.append(path)
        selected = base.read(drive / "RESULT.json")["selected"]
        assert selected["modeled_signed_plan_admitted"] and selected["total_native_cap"] == 24000
        assert all(row["passed"] and row["stop_native"] == 2200 for row in selected["segments"])
        zero = base.read(scope / "ZERO_INPUTS.json")
        assert zero["release_id"] == base.read(zero_receipt)["release_id"]
        indexed = indexer.indexed_members(base, zero_receipt, token)
        for name, digest in zero["files"].items():
            assert inherited.setdefault(name, digest) == indexed[name] == digest
        sources.extend((received, zero_receipt))
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner = OUT / "OWNED_CHILD"
    owner.touch(exist_ok=False)
    freeze(base, record, [*sources, once], "Freeze physical references on the four newly registered layouts",
           remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for key, state in states.items():
        if state["qualification"] != "admitted":
            continue
        if time.monotonic() + 2700 > deadline:
            break
        label, scope = key.replace("_", "-"), OUT / key
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        drive = scope / "drive"
        extras = [drive / name for name in ("SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json", "SOURCE_MANIFEST.json")
                  if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope, [*sources, once, remote, console, owner, *extras])
        publications.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            state.update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (result, *(drive / f"{name}.json" for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        state.update(base.read(result), release_id=base.read(receipt)["release_id"])

    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"layouts": states, "new_formal_method_assignments": 0}))
    receipt = helper.publish(base, "summary", result.parent.parent, [*sources, once, remote, owner, *publications])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
