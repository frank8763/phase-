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
WAVE="phase-v2552-far-full-stop-commitment-bank"
ANCHOR=RUNS/"v2541_heldout_dynamic_full_stop_live_restart"
KEY="away_from_wall_at_start"
BRANCH=RUNS/"v2551_vertical_common_full_stop_departure"
STATIC=RUNS/"v2514_heldout_static_four_methods"
PRIOR=ANCHOR
RECOVERY=ANCHOR
CONDS=(KEY,)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline=time.monotonic()+3920
    while not (BRANCH/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",
                    "phase-v2551-vertical-common-full-stop-departure.service"]).returncode==0
        time.sleep(4)
    verify_closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (ANCHOR,):
        assert (scope/"QUEUE.once").is_file()
        verify_closed(scope)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    tag="phase-v2541-heldout-dynamic-full-stop-live-restart-away-from-wall-at-start"
    receipt=helper.receipt(tag)
    scope=ANCHOR/KEY/"drive"
    artifacts=[scope/(n+".json") for n in ("RESULT","INDEPENDENT_AUDIT","REPLAY","TRAJECTORY_AUDIT")]
    for path in artifacts:
        binding.bound_git(base,path,receipt)
        assert base.read(path)["passed"]
    pin=scope/"RESTART_CERTIFICATES.jsonl"
    binding.bound_git(base,pin,receipt)
    assert base.read(artifacts[0])["exact_history_through_full_stop"]==6060
    build=STATIC/"BUILD.json"
    binary=ROOT/base.read(build)["binary_path"]
    assert binding.digest(record,binary)==base.read(build)["binary_sha256"]
    sources=[receipt,pin,build,binary,*artifacts,*(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py")),
             EXP/"v1044_curvature_speed_prediction/model.py",
             EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py",
             EXP/"v2361_crossing_periodic_constraint_tube/tube.py",
             EXP/"v2534_heldout_dynamic_refusal_contractor/run.py"]
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    index=indexer.indexed_members(base,receipt,token)
    raw={}
    for name in ("SETUP.json","INITIAL_STATE.npz","SENSORS.json.gz","BODY_COMMANDS.json","NATIVE_TRACE.npz"):
        p=scope/"vehicle"/name
        key=str(p.relative_to(ROOT))
        assert binding.digest(record,p)==index[key]
        raw[key]=index[key]
    once = OUT/"QUEUE.once"
    with once.open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze fixed whole-tail commitment bank on the measured far stopped root", remote, raw)
    gate,saved = ROOT/"REVIEW_PENDING", OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log = helper.invoke(base, "far-commitment", "screen", 500)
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
