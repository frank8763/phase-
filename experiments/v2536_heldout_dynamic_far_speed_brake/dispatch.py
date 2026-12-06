"""Use remotely verified stationary records for both departure forecasts."""
from datetime import datetime, timezone
import importlib.util
import os
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS, EXP = ROOT/"runs", ROOT/"experiments"
OUT = RUNS/HERE.name
PRIOR = RUNS/"v2532_heldout_dynamic_live_reference"
PRIOR_WAVE = "phase-v2532-heldout-dynamic-live-reference"
RECOVERY = RUNS/"v2533_heldout_dynamic_reference_audit_recovery"
RECOVERY_WAVE = "phase-v2533-heldout-dynamic-reference-audit-recovery"
WAVE = "phase-v2536-heldout-dynamic-far-speed-brake"
STATIC = RUNS/"v2514_heldout_static_four_methods"
CONDS = ("away_from_wall_at_start",)
REFRESH = RUNS/"v2535_heldout_dynamic_live_periodic_refresh"
REFRESH_WAVE = "phase-v2535-heldout-dynamic-live-periodic-refresh"
EXACT = RUNS/"v2534_heldout_dynamic_refusal_contractor"
EXACT_WAVE = "phase-v2534-heldout-dynamic-refusal-contractor"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline=time.monotonic()+1500
    while not (REFRESH/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",REFRESH_WAVE+".service"]).returncode==0
        time.sleep(4)
    verify_closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR, RECOVERY, EXACT):
        assert (scope/"QUEUE.once").is_file()
        verify_closed(scope)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    summary = RECOVERY/"SUMMARY/drive/RESULT.json"
    receipt = helper.receipt(RECOVERY_WAVE+"-summary")
    binding.bound_git(base,summary,receipt)
    states = base.read(summary)["conditions"]
    exact_result = EXACT/"drive/RESULT.json"
    exact_receipt = helper.receipt(EXACT_WAVE+"-readout")
    binding.bound_git(base,exact_result,exact_receipt)
    assert not base.read(exact_result)["conditions"][CONDS[0]]["qualified_refinement"]
    token = record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    frozen=PRIOR/"SOURCE_READBACK.json"
    raw=base.read(frozen)["files"]
    build=STATIC/"BUILD.json"
    binary=ROOT/base.read(build)["binary_path"]
    assert binding.digest(record,binary)==base.read(build)["binary_sha256"]
    sources=[summary,receipt,frozen,build,binary,exact_result,exact_receipt, *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py"))]
    sources += [EXP/name for name in ("v2361_crossing_periodic_constraint_tube/tube.py",
                "v2531_heldout_dynamic_steering_gate/steering_certificate.py")]
    for key in CONDS:
        audit = states[key]["recovered_audit"]
        if not isinstance(audit,dict) or not audit.get("passed") or audit.get("observation")!="safety_refusal":
            continue
        name=key.replace("_","-")
        audit_receipt=helper.receipt(RECOVERY_WAVE+"-"+name)
        report=RECOVERY/key/"drive/RESULT.json"
        binding.bound_git(base,report,audit_receipt)
        sources.extend((report,audit_receipt))
        receipt=helper.receipt(PRIOR_WAVE+"-"+name)
        archived=PRIOR/key/"drive"
        binding.bound_git(base,archived/"MOVING_CERTIFICATES.jsonl",receipt)
        sources.extend((receipt,archived/"MOVING_CERTIFICATES.jsonl"))
        members=indexer.indexed_members(base,receipt,token)
        for member in ("NATIVE_TRACE.npz","SENSORS.json.gz","BODY_COMMANDS.json","INITIAL_STATE.npz","SETUP.json"):
            file=archived/"vehicle"/member
            relative=str(file.relative_to(ROOT))
            assert binding.digest(record,file)==members[relative]
            raw[relative]=members[relative]
    once = OUT/"QUEUE.once"
    with once.open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze two speeds with the original curvature and unchanged causal stopping gate", remote, raw)
    gate,saved = ROOT/"REVIEW_PENDING", OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log = helper.invoke(base, "far-phase", "screen", 300)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT/"OWNED_CHILD"
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, log, *([owner] if owner.is_file() else [])])
    binding.bound_git(base, OUT/"drive/RESULT.json", receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
