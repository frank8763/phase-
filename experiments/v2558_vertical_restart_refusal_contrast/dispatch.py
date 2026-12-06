"""Freeze measured post-restart refusal roots from the verified physical wave."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT/"experiments",ROOT/"runs"
OUT = RUNS/HERE.name
PARENT = RUNS/"v2557_vertical_receding_restart"
RECOVERY = RUNS/"v2559_vertical_restart_audit_recovery"
STATIC = RUNS/"v2519_heldout_layout_extension_four_methods"
PARENT_WAVE = "phase-v2557-vertical-receding-restart"
RECOVERY_WAVE = "phase-v2559-vertical-restart-audit-recovery"
WAVE = "phase-v2558-vertical-restart-refusal-contrast"
PHASES = ("horizontal_east_limit","horizontal_west_limit")
EAST,WEST = PHASES


def audited(state):
    return state.get("supplementary_classification",state.get("classification")) in (
        "safety_refusal","strict_arrival","other_nonarrival",
    )


def data_for(key):
    return (PARENT if key == EAST else RECOVERY)/key/"drive"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (RECOVERY/"QUEUE.once").is_file()
    load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed(RECOVERY)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT,helper.HERE,helper.WAVE = OUT,HERE,WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    summary_file = RECOVERY/"SUMMARY/drive/RESULT.json"
    summary_receipt = helper.receipt(RECOVERY_WAVE+"-summary")
    binding.bound_git(base,summary_file,summary_receipt)
    states = base.read(summary_file)["conditions"]
    build = STATIC/"BUILD.json"
    binary = ROOT/base.read(build)["binary_path"]
    assert binding.digest(record,binary) == base.read(build)["binary_sha256"]
    inputs = {
        "v2547_vertical_dynamic_native_zero/horizontal_axis.py",
        "v2531_heldout_dynamic_steering_gate/steering_certificate.py",
        "v2352_online_entry_trace_validation/screen.py",
        "v2385_shifted_certificates_attribution/screen.py",
        "v2326_global_static_bound_allocator/run_fixed.py",
        "v2390_dense_causal_prospective/run.py",
        "v2361_crossing_periodic_constraint_tube/tube.py",
        "v2305_crossing_brake/screen.py",
    }
    sources = [summary_file,summary_receipt,build,binary,
               *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py")),
               *(EXP/path for path in sorted(inputs))]
    raw = {}
    assert any(audited(state) for state in states.values())
    for key in PHASES:
        if not audited(states[key]):
            continue
        drive = data_for(key)
        receipt = helper.receipt(PARENT_WAVE+"-horizontal-east-limit" if key == EAST else RECOVERY_WAVE+"-west-physical")
        audit_receipt = helper.receipt(RECOVERY_WAVE+"-east-audit") if key == EAST else receipt
        sources.extend((receipt,audit_receipt))
        for name in ("RESULT","TRAJECTORY_AUDIT","CAUSAL_AUDIT","REPLAY","INDEPENDENT_AUDIT"):
            physical = name in ("REPLAY","INDEPENDENT_AUDIT")
            path = (drive if physical else RECOVERY/key/"drive")/(name+".json")
            binding.bound_git(base,path,receipt if physical else audit_receipt)
            assert base.read(path)["passed"]
            sources.append(path)
        journal = drive/"RESTART_CERTIFICATES.jsonl"
        binding.bound_git(base,journal,receipt)
        sources.append(journal)
        index = indexer.indexed_members(base,receipt,token)
        for name in ("SETUP.json","INITIAL_STATE.npz","NATIVE_TRACE.npz","BODY_COMMANDS.json","SENSORS.json.gz"):
            path = drive/"vehicle"/name
            relative = str(path.relative_to(ROOT))
            assert binding.digest(record,path) == index[relative],relative
            raw[relative] = index[relative]
    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze exact measured vertical post-restart refusal contrasts",remote,raw)
    gate,saved = ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log = helper.invoke(base,"both-phases","screen",480)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    receipt = helper.publish(base,"readout",OUT,[*sources,remote,log,OUT/"OWNED_CHILD"])
    binding.bound_git(base,OUT/"drive/RESULT.json",receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
