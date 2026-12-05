"""Wait for the vertical evidence wave, then run the fixed-duration B arm once."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2399_fixed_duration_ablation"
WAVE = "phase-v2399-fixed-duration"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_parent():
    deadline = time.monotonic() + 9900
    parent = RUNS / "v2398_vertical_refusal_diagnostic"
    while not (parent / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2398-vertical-refusal"]).returncode == 0
        time.sleep(10)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    owner = parent / "OWNED_CHILD"
    if owner.exists():
        _, pid, ticks, former_boot = owner.read_text().split()
        stat = Path("/proc") / pid / "stat"
        if stat.is_file():
            assert former_boot != boot or stat.read_text().rsplit(")", 1)[1].split()[19] != ticks
    assert (RUNS / "v2397_vertical_source_continuation/QUEUE_EXIT").read_text().strip() == "0"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_parent()
    deadline = time.monotonic()+1740
    helper = load("phase_v2399_service", EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    dense = helper.load(EXP / "v2390_dense_causal_prospective/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    publish = helper.publish

    def publish_dynamic(base, label, scope, extra):
        drive = scope / "drive"
        audit_outputs = [drive / name for name in ("TRAJECTORY_AUDIT.json", "LONG_CERTIFICATE.json", "LONG_ATTEMPTS.jsonl")]
        return publish(base, label, scope, [*extra, *(path for path in audit_outputs if path.is_file())])

    helper.publish = publish_dynamic
    dense.OUT = OUT
    record = base.record
    record.transport.api = base.transport_api
    grid = RUNS / "v2389_shifted_dense_observation/drive/RESULT.json"
    original = RUNS / "v2390_dense_causal_prospective"
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    source += [EXP / "v2390_dense_causal_prospective" / name for name in ("run.py", "dispatch.py")]
    source += [EXP / name for name in ("v2382_shifted_crossing_pairs/run.py",
                "v2382_shifted_crossing_pairs/audit.py", "v2352_online_entry_trace_validation/screen.py",
                "v2372_b_allocator_exact_audit/audit.py", "v2385_shifted_certificates_attribution/screen.py",
                "v2361_crossing_periodic_constraint_tube/tube.py")]
    proof_files = {"phase-v2389-dense-history-readout": grid}
    for case in ("minus30", "plus30"):
        proof_files[f"phase-v2390-dense-causal-{case}-comparison"] = original / case / "PAIR/drive/RESULT.json"
        proof_files[f"phase-v2390-dense-causal-{case}-dense"] = original / case / "visible_crossing_B/DENSE/drive/LONG_CERTIFICATE.json"
    for tag, path in proof_files.items():
        receipt = helper.receipt(tag)
        transport.bound_git(base, path, receipt)
        source += [path, receipt]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    state = {"rehearsal": "unexecuted", "physical": "unexecuted", "pair_verified": False}
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        dense.case_run(base, helper, "minus30", source, state, deadline)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(state))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"minus30": state, "new_formal_tasks": 0}))
    result = OUT / "minus30/PAIR/drive/RESULT.json"
    extra = [OUT / "ASSIGNMENTS.json", OUT / "QUEUE.once", OUT / "OWNED_CHILD"]
    if result.is_file():
        extra += [result, helper.receipt(WAVE+"-minus30-comparison")]
    helper.publish(base, "summary", summary, extra)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
