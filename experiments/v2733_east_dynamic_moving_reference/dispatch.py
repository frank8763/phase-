"""Bind the audited east histories and unchanged static request tape."""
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
PRIOR = RUNS / "v2731_new_layout_dynamic_zero"
PRIOR_WAVE = "phase-v2731-new-layout-dynamic-zero"
STOPPED = RUNS / "v2732_east_dynamic_stationary_reference"
STOPPED_WAVE = "phase-v2732-east-dynamic-stationary-reference"
WAVE = "phase-v2733-east-dynamic-moving-reference"
KEYS = tuple(f"east_opening_negative_offset_{phase}_axis_limit" for phase in ("positive", "negative"))
TRACE = {key: STOPPED / key / "REFERENCE/drive" for key in KEYS}
REQUESTS = RUNS / "v2727_new_layout_native_qualification/east_opening_negative_offset/PREDICTION/drive/SIGNED_REQUESTS.json"
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 8800
    while not (STOPPED / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", STOPPED_WAVE]).returncode:
            assert (STOPPED / "QUEUE_EXIT").is_file(), "Stationary references lack an owned terminal record"
            break
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(STOPPED)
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

    def read_verified(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
        return base.read(path)

    summary, source_proof = (STOPPED / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    summary_receipt = helper.receipt(STOPPED_WAVE + "-summary")
    summary_index = indexer.indexed_members(base, summary_receipt, token)
    ledger = read_verified(summary, summary_receipt, summary_index)["conditions"]
    inherited = dict(read_verified(source_proof, summary_receipt, summary_index)["files"])
    sources = [summary, source_proof, summary_receipt, STOPPED / "QUEUE_EXIT", STOPPED / "OWNED_CHILD",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")),
               EXP / "v2710_north_dynamic_moving_reference/audit.py"]
    paired = set(ledger) == set(KEYS) and all(ledger[key]["qualification"] == "admitted" for key in KEYS)
    if paired:
        request_proof = helper.receipt("phase-v2727-new-layout-native-qualification-east-opening-negative-offset-prediction")
        plan_index = indexer.indexed_members(base, request_proof, token)
        plan = REQUESTS.with_name("RESULT.json")
        assert read_verified(plan, request_proof, plan_index)["selected"]["moving_native"] == 12290
        schedule = read_verified(REQUESTS, request_proof, plan_index)
        assert len(schedule) == 14490 and all(row == [0., 0.] for row in schedule[-2200:])
        sources.extend((request_proof, plan, REQUESTS))
        for key in KEYS:
            label = key.replace("_", "-")
            receipt = helper.receipt(f"{STOPPED_WAVE}-{label}-full-stop")
            index = indexer.indexed_members(base, receipt, token)
            assert ledger[key]["release_id"] == base.read(receipt)["release_id"]
            drive = TRACE[key]
            for path in (drive / "RESULT.json", *(drive / name for name in AUDITS)):
                assert read_verified(path, receipt, index)["passed"]
                sources.append(path)
            sources.append(receipt)
            for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "NATIVE_TRACE.npz", "CONTACTS.json.gz", "scene_model.mjb"):
                relative = str((drive / "vehicle" / name).relative_to(ROOT))
                assert inherited.setdefault(relative, index[relative]) == index[relative]
            zero = PRIOR / key / "REFERENCE/drive/RESULT.json"
            zero_receipt = helper.receipt(f"{PRIOR_WAVE}-{label}-native-zero")
            assert binder.bound_git(base, zero, zero_receipt)["verified_members"] > 0
            sources.extend((zero, zero_receipt))
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Freeze the paired east moving references and exact stationary anchors", frozen, inherited)
    states = {key: {"classification": "unexecuted", "stationary_qualification": ledger[key]["qualification"]} for key in KEYS}
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for key in (KEYS if paired else ()):
        if time.monotonic() + 3800 > deadline:
            break
        label, scope = key.replace("_", "-"), OUT / key
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 3600)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        drive = scope / "drive"
        extras = [drive / name for name in ("REFERENCE_CERTIFICATES.jsonl", "RECONSTRUCTED_CERTIFICATES.jsonl", "SOURCE_MANIFEST.json")
                  if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope, [*sources, frozen, console, owner, *extras])
        publications.append(receipt)
        state = states[key]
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
    record.save(result, record.transport.encoded({"conditions": states, "new_method_outcomes": 0, "new_formal_outcomes": 0}))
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
