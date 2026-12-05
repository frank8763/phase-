"""Run both immutable dynamic candidates after remote reference admission."""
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
OUT = RUNS / "v2407_joint_crossing_pairs"
PARENT = RUNS / "v2406_joint_crossing_references"
PARENT_UNIT = "phase-v2406-joint-crossing-references"
WAVE = "phase-v2407-joint-crossing-pairs"
ARMS = ("LONG", "DENSE")
CASES = ("minus30", "plus30")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_parent():
    limit = time.monotonic()+11950
    while not (PARENT / "QUEUE_EXIT").is_file():
        assert time.monotonic() < limit
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT_UNIT]).returncode == 0
        time.sleep(10)
    assert (PARENT / "QUEUE_EXIT").read_text().strip() == "0"
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in (PARENT / "OWNED_CHILD").read_text().splitlines():
        unit, pid, ticks, old_boot = line.split()
        path = Path("/proc") / pid / "stat"
        if path.is_file():
            assert boot != old_boot or path.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_parent()
    deadline = time.monotonic()+4430
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    wrapper = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    wrapper.OUT, wrapper.HERE, wrapper.WAVE = OUT, HERE, WAVE
    wrapper.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    standard = helper.load(EXP / "v2382_shifted_crossing_pairs/dispatch.py")
    standard.OUT, standard.PARENT, standard.ARMS = OUT, PARENT, ARMS
    parent_receipt = helper.receipt(PARENT_UNIT+"-summary")
    assignments = PARENT / "ASSIGNMENTS.json"
    wrapper.bound_git(base, assignments, parent_receipt)
    admission = base.read(assignments)
    record_publish = helper.publish
    receipt = helper.receipt

    def publish(base, label, scope, extras):
        drive = scope / "drive"
        evidence = [drive / name for name in ("TRAJECTORY_AUDIT.json", "LONG_CERTIFICATE.json", "LONG_ATTEMPTS.jsonl")]
        return record_publish(base, label, scope, [*extras, *(path for path in evidence if path.is_file())])

    def reference_receipt(tag):
        return receipt(tag.replace("phase-v2381-shifted-crossing", PARENT_UNIT, 1))

    helper.publish, helper.receipt = publish, reference_receipt
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    source += [parent_receipt, assignments]
    source += [EXP / name for name in ("v2382_shifted_crossing_pairs/run.py", "v2382_shifted_crossing_pairs/audit.py",
        "v2382_shifted_crossing_pairs/dispatch.py", "v2390_dense_causal_prospective/run.py",
        "v2361_crossing_periodic_constraint_tube/tube.py", "v2372_b_allocator_exact_audit/audit.py")]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {case: {"LONG": "unexecuted", "DENSE": "unexecuted", "pair_verified": False} for case in CASES}
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for case in CASES:
            row = admission[case]
            if row["reference"] != "arrival" or row["first_short_native"] is None:
                states[case]["admission"] = "reference_or_causal_departure_unavailable"
                continue
            if not standard.run_case(case, states[case], source, base, helper, deadline):
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"candidate_cases": states, "new_formal_tasks": 0}))
    report = [OUT / case / "PAIR/drive/RESULT.json" for case in CASES]
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", parent_receipt,
                                            *(path for path in report if path.is_file())])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
