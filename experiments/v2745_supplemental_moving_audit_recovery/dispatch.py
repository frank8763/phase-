"""Bind the censored tape and resume only the unused original slots."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
ORIGINAL = RUNS / "v2744_supplemental_dynamic_moving_references"
WAVE = "phase-v2745-supplemental-moving-audit-recovery"
CUTOFF = datetime.fromisoformat("2026-12-07T09:13:57+08:00").timestamp()


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


registered = load(EXP / ORIGINAL.name / "dispatch.py")
KEYS, PRIOR, REQUESTS, ROUTES, TRACE, AUDITS = (
    registered.KEYS, registered.PRIOR, registered.REQUESTS, registered.ROUTES, registered.TRACE, registered.AUDITS)
SOUTH = KEYS[0]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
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

    def read_verified(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == index[name]
        return base.read(path)

    old_summary = ORIGINAL / "SUMMARY/drive/RESULT.json"
    old_source = ORIGINAL / "SOURCE_READBACK.json"
    summary_receipt = helper.receipt(registered.WAVE + "-summary")
    summary_index = indexer.indexed_members(base, summary_receipt, token)
    old_states = read_verified(old_summary, summary_receipt, summary_index)["conditions"]
    inherited = dict(read_verified(old_source, summary_receipt, summary_index)["files"])
    assert set(old_states) == set(KEYS)
    assert all(row["stationary_qualification"] == "admitted" for row in old_states.values())
    assert old_states[SOUTH]["classification"] == "technical_censor"
    for key in KEYS[1:]:
        assert old_states[key]["classification"] == "unexecuted" and not (ORIGINAL / key).exists()
    old_once, old_exit, old_owner = (ORIGINAL / name for name in ("QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD"))
    label = SOUTH.replace("_", "-")
    original_console = ORIGINAL / f"{label}-capture.console"
    assert "KeyError: 'minimum_clearance_m'" in original_console.read_text()
    assert len(old_owner.read_text().splitlines()) == 1 and label in old_owner.read_text()
    failed = ORIGINAL / SOUTH / "drive"
    failed_receipt = helper.receipt(f"{registered.WAVE}-{label}-physical")
    failed_index = indexer.indexed_members(base, failed_receipt, token)
    assert old_states[SOUTH]["release_id"] == base.read(failed_receipt)["release_id"]
    failure = failed / "FAILURE.json"
    assert read_verified(failure, failed_receipt, failed_index)["physical_steps"] == 6695
    replay = failed / "REPLAY.json"
    proof = read_verified(replay, failed_receipt, failed_index)
    assert proof["passed"] and proof["replay_native"] == 6695 and proof["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
    recorded = [failed / name for name in ("CAPABILITY_SUMMARY.json", "SOURCE_MANIFEST.json", "REFERENCE_CERTIFICATES.jsonl")]
    recorded.extend(failed / "vehicle" / name for name in (
        "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "BODY_COMMANDS.json", "SETUP.json", "SENSORS.json.gz", "CONTACTS.json.gz"))
    for path in recorded + [original_console]:
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, failed_index[name]) == failed_index[name]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [once, old_once, old_exit, old_owner, old_summary, old_source, summary_receipt, failed_receipt,
               failure, replay, original_console, *recorded[:3],
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")),
               EXP / "v2281_strong_common_comparison/independent_audit.py"]
    freeze(base, record, sources, "Bind the saved supplemental moving tape and correct its audit input schema", frozen, inherited)

    states = {key: {"classification": "unexecuted", "original_classification": old_states[key]["classification"],
                    "new_physical_steps": 0} for key in KEYS}
    publications = []
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for key in KEYS:
        recover = key == SOUTH
        bound = 600 if recover else 3600
        if time.time() + bound + 180 > CUTOFF:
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
        extras = [drive / name for name in ("REFERENCE_CERTIFICATES.jsonl", "RECONSTRUCTED_CERTIFICATES.jsonl",
                 "SOURCE_MANIFEST.json", "CAPABILITY_SUMMARY.json") if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-{'saved-audit' if recover else 'physical'}", scope,
                                 [*sources, frozen, console, owner, *extras])
        publications.append(receipt)
        states[key]["release_id"] = base.read(receipt)["release_id"]
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            failed_state = base.read(failure)
            states[key].update(classification="technical_censor", failure=failed_state,
                               new_physical_steps=0 if recover else failed_state.get("physical_steps"))
            break
        for path in (result, *(drive / name for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        value = base.read(result)
        states[key].update(value, new_physical_steps=0 if recover else value["physical_steps"])
        if states[key]["classification"] == "technical_censor":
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
