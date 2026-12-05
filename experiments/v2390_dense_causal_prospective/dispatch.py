"""Run the two separately bounded dense causal variants and archive the outcomes."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2390_dense_causal_prospective"
PRIOR = RUNS / "v2382_shifted_crossing_pairs"
DENSE = RUNS / "v2389_shifted_dense_observation"
KEY = "visible_crossing_B"
TAG = "phase-v2390-dense-causal"


def case_run(base, helper, case, frozen, state, deadline):
    record = base.record
    scope = OUT / case
    scope.mkdir(exist_ok=False)
    parent = PRIOR / case
    short = helper.receipt(f"phase-v2382-shifted-crossing-pair-{case}-short")
    long = helper.receipt(f"phase-v2382-shifted-crossing-pair-{case}-long")
    paired = helper.receipt(f"phase-v2382-shifted-crossing-pair-{case}-pair")
    verification = base.read(paired)
    comparison = parent / "PAIR/drive/RESULT.json"
    assert record.transport.sha(comparison.read_bytes()) == verification["git_readback"]["files"][str(comparison.relative_to(ROOT))]
    assert base.read(comparison)["passed"] and base.read(comparison)["causal_trigger_native"] is None
    old_setup, old_task = [parent / name for name in ("PREFLIGHT.json", "CANDIDATE_TASKS.json")]
    old_files = base.read(short)["git_readback"]["files"]
    for path in (old_setup, old_task):
        assert record.transport.sha(path.read_bytes()) == old_files[str(path.relative_to(ROOT))]
    preflight, task = [scope / path.name for path in (old_setup, old_task)]
    record.save(preflight, old_setup.read_bytes())
    record.save(task, old_task.read_bytes())
    archived = RUNS / "v2386_shifted_time_length_screen/INPUTS.json"
    raw = base.read(archived)
    stamp = str((parent / KEY / "SHORT/drive").relative_to(ROOT)) + "/"
    inputs = {name: digest for name, digest in raw.items() if name.startswith(stamp)}
    inputs.update(base.read(parent / "ACTUAL_REFERENCE_INPUTS.json"))
    assert inputs and all(record.transport.sha((ROOT / name).read_bytes()) == digest for name, digest in inputs.items())
    binding = scope / "ARCHIVE_INPUTS.json"
    record.save(binding, record.transport.encoded(inputs))
    frozen = [*frozen, preflight, task, binding, short, long, paired, comparison]
    proof = scope / "SOURCE_READBACK.json"
    with base.locks():
        record.sync(frozen, f"Freeze the prospective dense-history {case} continuation")
        record.save(proof, record.transport.encoded(record.readback(frozen)))
    console = helper.invoke(base, case, "preflight", 120)
    rehearsal = scope / "REHEARSAL_RESULT.json"
    if not rehearsal.is_file() or not base.read(rehearsal)["passed"]:
        helper.publish(base, f"{case}-preflight", scope / "ENTRY", [*frozen, proof, console])
        return False
    state["rehearsal"] = "passed"
    admission = scope / "ADMISSION_READBACK.json"
    with base.locks():
        record.sync([rehearsal], f"Verify exact production selection on the archived {case} record")
        record.save(admission, record.transport.encoded(record.readback([*frozen, rehearsal])))
    if time.monotonic()+900 > deadline:
        return False
    state["physical"] = "technical_censor"
    log = helper.invoke(base, case, "DENSE", 720)
    path = scope / KEY / "DENSE"
    drive = path / "drive"
    register = drive / "BOOTSTRAP.jsonl"
    extras = [*frozen, proof, console, rehearsal, admission, log, *([register] if register.is_file() else [])]
    receipt = helper.publish(base, f"{case}-dense", path, extras)
    classify = helper.load(ROOT / "experiments/v2357_crossing_a_paired_commitment/dispatch.py").classify
    state["physical"] = classify(base, path)
    if state["physical"] == "technical_censor":
        return False
    comparison_scope = scope / "PAIR"
    (comparison_scope / "drive").mkdir(parents=True)
    log = helper.invoke(base, case, "compare", 90)
    helper.publish(base, f"{case}-comparison", comparison_scope, [receipt, paired, drive / "RESULT.json", log])
    state["pair_verified"] = (comparison_scope / "drive/RESULT.json").is_file()
    return state["pair_verified"]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2700
    spec = importlib.util.spec_from_file_location("phase_v2390_service", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, TAG
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    dense = helper.receipt("phase-v2389-dense-history-readout")
    result = DENSE / "drive/RESULT.json"
    receipt = base.read(dense)
    assert (DENSE / "QUEUE_EXIT").read_text().strip() == "0" and receipt["verified_members"] > 0
    assert record.transport.sha(result.read_bytes()) == receipt["git_readback"]["files"][str(result.relative_to(ROOT))]
    archive_inputs = RUNS / "v2386_shifted_time_length_screen/INPUTS.json"
    proof = base.read(helper.receipt("phase-v2386-shifted-time-length-grid"))
    assert record.transport.sha(archive_inputs.read_bytes()) == proof["git_readback"]["files"][str(archive_inputs.relative_to(ROOT))]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "compare.py", "dispatch.py")]
    source += [dense, result, archive_inputs]
    modules = ROOT / "experiments"
    source += [modules / name for name in ("v2382_shifted_crossing_pairs/run.py", "v2382_shifted_crossing_pairs/audit.py",
        "v2385_shifted_certificates_attribution/screen.py", "v2372_b_allocator_exact_audit/audit.py",
        "v2361_crossing_periodic_constraint_tube/tube.py", "v2352_online_entry_trace_validation/screen.py")]
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {case: {"rehearsal": "unexecuted", "physical": "unexecuted", "pair_verified": False} for case in ("minus30", "plus30")}
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for case, state in states.items():
            if not case_run(base, helper, case, source, state, deadline):
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"conditions": states, "new_formal_tasks": 0}))
    extra = [OUT / case / "PAIR/drive/RESULT.json" for case in states]
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", *(path for path in extra if path.is_file())])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
