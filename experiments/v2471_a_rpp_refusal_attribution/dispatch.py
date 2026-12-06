"""Bind the archived RPP first refusal before testing the fixed-factor grid."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2471-a-rpp-refusal-attribution"
CASE = "visible_crossing_A"
ARMS = ("rpp",)
ROOTS = {}
PARENT = RUNS / "v2450_a_bounded_causal_timing_transfer"
PREVIOUS = RUNS / "v2470_a_rpp_common_dynamic_controller"
OLD_WAVE = "phase-v2470-a-rpp-common-dynamic-controller"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    until = time.monotonic() + 600
    while not (PREVIOUS / "QUEUE_EXIT").is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", OLD_WAVE]).returncode == 0
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PREVIOUS)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Fixed saved-root forecast-age, steering and commitment contrasts on the RPP refusal."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    drive = PREVIOUS / CASE / "NAVIGATE/drive"
    receipt = helper.receipt(OLD_WAVE + "-rpp-physical")
    source.append(receipt)
    journal = drive / "RPP_DECISIONS.jsonl"
    status = drive / "RESULT.json"
    binder.bound_git(base, status, receipt)
    assert base.read(status)["termination"] == "RPP_COMMON_GATE_REFUSED"
    for path in (status, journal, drive / "ACTIVE_OBSERVATION.jsonl", drive / "REPLAY.json",
                 drive / "TRAJECTORY_AUDIT.json", drive / "PAIR_ENTRY_AUDIT.json",
                 PREVIOUS / "PREFLIGHT.json", PREVIOUS / "CANDIDATE_TASKS.json"):
        binder.bound_git(base, path, receipt)
        source.append(path)
    for name in ("REPLAY.json", "TRAJECTORY_AUDIT.json", "PAIR_ENTRY_AUDIT.json"):
        assert base.read(drive / name)["passed"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    index = indexer.indexed_members(base, receipt, token)
    inherited = {}
    for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz"):
        path = drive / "vehicle" / name
        relative = str(path.relative_to(ROOT))
        assert binder.digest(record, path) == index[relative]
        inherited[relative] = index[relative]
    source.extend(EXP / name for name in (
        "v2469_dynamic_native_proposal_binding/run.py", "v2439_a_causal_paired_navigation/run.py",
        "v2437_a_causal_full_ray_history/screen.py", "v2352_online_entry_trace_validation/screen.py",
        "v2385_shifted_certificates_attribution/screen.py",
    ))
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the RPP first-refusal factor contrasts", proof, inherited)
    ready, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert ready.read_text().startswith("V2332 alternate dynamic phase closed")
        ready.rename(saved)
    try:
        console = helper.invoke(base, "registered", "compute", 300)
    finally:
        with base.locks():
            assert not ready.exists()
            saved.rename(ready)
    owner = OUT / "OWNED_CHILD"
    closure = helper.publish(base, "readout", OUT, [*source, proof, console, *([owner] if owner.is_file() else [])])
    output = OUT / "drive/RESULT.json"
    binder.bound_git(base, output, closure)
    assert base.read(output)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
