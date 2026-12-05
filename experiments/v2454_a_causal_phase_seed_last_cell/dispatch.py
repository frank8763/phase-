"""Preserve the old failed ledger and run only its never-acquired last cell."""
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
OUT = RUNS / "v2454_a_causal_phase_seed_last_cell"
PREVIOUS = RUNS / "v2452_a_causal_phase_seed_cross"
PARENT = RUNS / "v2439_a_causal_paired_navigation"
CASE = "visible_crossing_A"
LABEL = "p2-s07"
CELLS = {LABEL: (2, 10060107)}
ARMS = ("stationary", "active")
WAVE = "phase-v2454-a-causal-phase-seed-last-cell"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_unused():
    assert (PREVIOUS / "QUEUE_EXIT").read_text().strip() == "1"
    old = PREVIOUS / LABEL
    assert sorted(item.name for item in old.iterdir()) == ["SOURCE_READBACK.json", "TASKS.json"]
    owner = PREVIOUS / "OWNED_CHILD"
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in owner.read_text().splitlines():
        unit, pid, start, then = line.split()
        assert LABEL not in unit
        current = Path(f"/proc/{pid}/stat")
        if current.is_file():
            assert then != boot or current.read_text().rsplit(")", 1)[1].split()[19] != start
    assert (RUNS / "v2453_a_causal_phase_seed_readout/QUEUE_EXIT").read_text().strip() == "1"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2640
    verify_unused()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    matrix = load(EXP / "v2452_a_causal_phase_seed_cross/dispatch.py")
    matrix.OUT = OUT
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Single previously unexecuted Phase A1 cross cell, preserving the old failure."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    scope = PREVIOUS / LABEL
    reference = helper.receipt("phase-v2452-a-causal-phase-seed-cross-p2-s06-measurement")
    for path in (scope / "TASKS.json", PREVIOUS / "SOURCE_READBACK.json", PREVIOUS / "REGISTERED_CELLS.json"):
        binding.bound_git(base, path, reference)
    definition = base.read(scope / "TASKS.json")["tasks"][CASE]
    assert definition["seed"] == 10060107 and definition["stop_native"] == 2200
    old_cells = {}
    anchors = [reference, scope / "TASKS.json", PREVIOUS / "SOURCE_READBACK.json", PREVIOUS / "REGISTERED_CELLS.json"]
    for label in ("p2-s06", "p1-s07"):
        ledger = PREVIOUS / label / "CELL_ASSIGNMENTS.json"
        old_cells[label] = base.read(ledger)
        anchors.append(ledger)
        for arm in ARMS:
            tag = f"phase-v2452-a-causal-phase-seed-cross-{label}-{arm}-physical"
            receipt = helper.receipt(tag)
            terminal = PREVIOUS / label / arm / CASE / "NAVIGATE/drive/RESULT.json"
            observed = old_cells[label][arm]
            binding.bound_git(base, terminal, receipt)
            actual = base.read(terminal)
            assert observed["release"] == base.read(receipt)["release_id"] and actual["stop_native"] == 2200
            assert actual["actual_native"] == observed["physical_native"]
            assert actual["goal_distance_m"] == observed["terminal_distance_m"]
            assert actual["development_pose_arrival"] == (observed["classification"] == "arrival")
            anchors.extend((receipt, terminal))
    raw = subprocess.check_output(["journalctl", "--user-unit=phase-v2452-a-causal-phase-seed-cross.service",
                                    "-n", "22", "--no-pager", "-o", "cat"], text=True)
    assert "FileExistsError" in raw and "/ASSIGNMENTS.json" in raw
    failure = OUT / "ORIGINAL_LEDGER_FAILURE.console"
    record.save(failure, ("Traceback"+raw.rsplit("Traceback", 1)[1]).encode())
    reader_failure = OUT / "ORIGINAL_READER_EXIT"
    record.save(reader_failure, (RUNS / "v2453_a_causal_phase_seed_readout/QUEUE_EXIT").read_bytes())
    folder = OUT / LABEL
    folder.mkdir()
    task = folder / "TASKS.json"
    record.save(task, (scope / "TASKS.json").read_bytes())
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    code = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    code.extend(EXP / name for name in ("v2452_a_causal_phase_seed_cross/dispatch.py",
        "v2450_a_bounded_causal_timing_transfer/continuation.py", "v2450_a_bounded_causal_timing_transfer/dispatch.py",
        "v2439_a_causal_paired_navigation/run.py", "v2421_a_active_view_capture/audit.py",
        "v2437_a_causal_full_ray_history/screen.py", "v2299_visible_crossing_reference/scene.py"))
    source = [*code, *anchors, task, once, PREVIOUS / "ASSIGNMENTS.json", PREVIOUS / "QUEUE_EXIT",
              PREVIOUS / "OWNED_CHILD", reader_failure, failure]
    proof = folder / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the previously unexecuted A1 phase/seed cell", proof)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    state = {arm: {"classification": "unexecuted", "physical_native": 0} for arm in ARMS}
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        closure = matrix.run_cell(base, binding, indexer, transfer, helper, LABEL, proof,
                                  source, state, deadline)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded({**old_cells, LABEL: state}))
    summary = OUT / "SUMMARY"
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "original_dispatch_exit": 1, "original_last_cell_status": "unexecuted",
        "last_cell": state, "new_formal_tasks": 0,
    }))
    child = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", failure, reader_failure,
                   once, *([child] if child.is_file() else []), *closure])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
