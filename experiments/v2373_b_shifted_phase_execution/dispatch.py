"""Run the two preregistered, unused B conditions after the supplemental audit."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2373_b_shifted_phase_execution"
REGISTERED = ROOT / "experiments/v2371_b_shifted_phase_pairs"
MODULES = ROOT / "experiments"
WAVE = "phase-v2373-b-shifted-execution"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+5400
    spec = importlib.util.spec_from_file_location("phase_v2373_registered_queue", REGISTERED / "dispatch.py")
    registered = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(registered)
    registered.OUT, registered.HERE, registered.WAVE = OUT, HERE, WAVE
    base = registered.load(MODULES / "v2323_global_static_pair/dispatch.py")
    record = base.record
    pending = ROOT / "runs/v2372_b_allocator_exact_audit"
    while not (pending / "QUEUE_EXIT").is_file():
        live = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2372-b-audit-closure.service"])
        assert live.returncode == 0 and time.monotonic()+3600 < deadline
        time.sleep(10)
    assert (pending / "QUEUE_EXIT").read_text().strip() == "0"
    recovered = pending / "drive/RESULT.json"
    assert base.read(recovered)["passed"]
    recovered_receipt = registered.receipt("phase-v2372-b-exact-allocator-audit")
    geometry_receipt = registered.receipt("phase-v2371-b-shifted-phases-geometry")
    geometry = registered.SCREEN / "drive/RESULT.json"
    for local, receipt in ((recovered, recovered_receipt), (geometry, geometry_receipt)):
        proof = base.read(receipt)
        assert proof["verified_members"] > 0 and proof["verified_blocks"] > 0
        assert record.transport.sha(local.read_bytes()) == proof["git_readback"]["files"][str(local.relative_to(ROOT))]
    interrupted = ROOT / "runs/v2371_b_shifted_phase_pairs"
    assert (interrupted / "QUEUE_EXIT").read_text().strip() == "1"
    assert not (interrupted / "QUEUE.once").exists()
    definitions = base.read(geometry)["registered_conditions"]
    assert [row["phase_shift_s"] for row in definitions] == [-4, 4]
    assert all(row["reference_task"]["seed"] == 10060101 for row in definitions)
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "compare.py", "dispatch.py")]
    source += [REGISTERED / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")]
    source += [MODULES / name for name in ("v2372_b_allocator_exact_audit/audit.py", "v2368_b_prospective_pair/audit.py",
        "v2357_crossing_a_paired_commitment/run.py", "v2357_crossing_a_paired_commitment/audit.py",
        "v2299_visible_crossing_reference/run.py", "v2299_visible_crossing_reference/audit.py",
        "v2299_visible_crossing_reference/scene.py")]
    source += [recovered, recovered_receipt, geometry, geometry_receipt, interrupted / "WAIT_FAILURE.console", interrupted / "QUEUE_EXIT"]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    states = {condition: {"reference": "unexecuted", "SHORT": "unexecuted", "LONG": "unexecuted", "pair_verified": False}
              for condition in registered.CONDITIONS}
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for condition, row in zip(registered.CONDITIONS, definitions, strict=True):
            if row["eligible_for_physical_reference"] and not registered.run_condition(
                base, condition, row["reference_task"], states[condition], source, deadline
            ):
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"conditions": states, "new_formal_tasks": 0}))
    compared = [OUT / condition / "PAIR/drive/RESULT.json" for condition in registered.CONDITIONS]
    registered.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", *source, *(path for path in compared if path.is_file())])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
