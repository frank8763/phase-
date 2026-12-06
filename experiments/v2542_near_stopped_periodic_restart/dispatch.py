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
NEAR = RUNS/"v2535_heldout_dynamic_live_periodic_refresh"
FAR = RUNS/"v2539_heldout_dynamic_far_fixed_speed"
SUPPLEMENT = RUNS/"v2537_heldout_refresh_audit_recovery"
WAVE = "phase-v2542-near-stopped-periodic-restart"
BASELINE=RUNS/"v2540_heldout_dynamic_stopped_restart"
BRANCH=RUNS/"v2541_heldout_dynamic_full_stop_live_restart"
STATIC = RUNS/"v2514_heldout_static_four_methods"
PRIOR = NEAR
RECOVERY = SUPPLEMENT
CONDS = ("near_wall_at_start",)
PHASES = {
    "near_wall_at_start": (NEAR, "phase-v2535-heldout-dynamic-live-periodic-refresh"),
}


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline=time.monotonic()+1300
    while not (BRANCH/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",
                    "phase-v2541-heldout-dynamic-full-stop-live-restart.service"]).returncode==0
        time.sleep(4)
    verify_closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (NEAR,SUPPLEMENT,BASELINE):
        assert (scope/"QUEUE.once").is_file()
        verify_closed(scope)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    audit_receipt=helper.receipt("phase-v2537-heldout-refresh-audit-recovery-readout")
    audit=SUPPLEMENT/"drive/RESULT.json"
    binding.bound_git(base,audit,audit_receipt)
    assert base.read(audit)["passed"]
    baseline=BASELINE/"drive/RESULT.json"
    baseline_receipt=helper.receipt("phase-v2540-heldout-dynamic-stopped-restart-readout")
    binding.bound_git(base,baseline,baseline_receipt)
    assert not base.read(baseline)["conditions"]["near_wall_at_start"]["late_restart_qualified"]
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    build=STATIC/"BUILD.json"
    binary=ROOT/base.read(build)["binary_path"]
    assert binding.digest(record,binary)==base.read(build)["binary_sha256"]
    sources=[audit,audit_receipt,build,binary,baseline,baseline_receipt,
             EXP/"v2540_heldout_dynamic_stopped_restart/run.py",
             EXP/"v2534_heldout_dynamic_refusal_contractor/run.py",
             EXP/"v2361_crossing_periodic_constraint_tube/tube.py",
             *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py")),
             EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py",
             EXP/"v2326_global_static_bound_allocator/run_fixed.py",
             EXP/"v2352_online_entry_trace_validation/screen.py",
             EXP/"v2305_crossing_brake/screen.py"]
    raw={}
    for key,(scope,wave) in PHASES.items():
        label=key.replace("_","-")
        receipt=helper.receipt(wave+"-"+label)
        directory=scope/key/"drive"
        proofs=[directory/name for name in ("MOVING_CERTIFICATES.jsonl","REPLAY.json",
                                             "INDEPENDENT_AUDIT.json","CAPABILITY_SUMMARY.json")]
        if scope==FAR:
            proofs.extend(directory/name for name in ("RESULT.json","TRAJECTORY_AUDIT.json"))
        for path in proofs:
            binding.bound_git(base,path,receipt)
        assert base.read(directory/"REPLAY.json")["passed"]
        assert base.read(directory/"INDEPENDENT_AUDIT.json")["passed"]
        sources.extend((receipt,*proofs))
        indexed=indexer.indexed_members(base,receipt,token)
        for name in ("SETUP.json","NATIVE_TRACE.npz","INITIAL_STATE.npz","SENSORS.json.gz",
                     "BODY_COMMANDS.json","CONTACTS.json.gz"):
            file=directory/"vehicle"/name
            relative=str(file.relative_to(ROOT))
            assert binding.digest(record,file)==indexed[relative],relative
            raw[relative]=indexed[relative]
    once = OUT/"QUEUE.once"
    with once.open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze periodic refinement at the fully parked near-phase root", remote, raw)
    gate,saved = ROOT/"REVIEW_PENDING", OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log = helper.invoke(base, "near-stopped", "screen", 360)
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
