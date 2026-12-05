"""Continue the existing expanded supervisor after verified transport recovery."""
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
OUT = RUNS / "v2403_vertical_grid_remaining"
PRIOR = RUNS / "v2400_vertical_common_grid"
RECOVERY = RUNS / "v2402_vertical_transport_recovery"
WAVE = "phase-v2403-vertical-grid-remaining"
NORTH, SOUTH = "north_south_full_pose", "south_north_full_pose"
METHODS = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (RECOVERY / "QUEUE_EXIT").read_text().strip() == "0"
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "1"
    old_claim = datetime.fromisoformat((PRIOR / "QUEUE.once").read_text().strip())
    seconds = 8850 - (datetime.now(timezone.utc)-old_claim).total_seconds()
    assert 960 < seconds < 8850
    deadline = time.monotonic()+seconds
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    wrapper = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    wrapper.OUT, wrapper.HERE, wrapper.WAVE = OUT, HERE, WAVE
    wrapper.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    old_source = PRIOR / "SOURCE_READBACK.json"
    old_receipt = helper.receipt("phase-v2400-vertical-common-grid-source")
    wrapper.bound_git(base, old_source, old_receipt)
    recovery = RECOVERY / "drive/RESULT.json"
    recovery_receipt = helper.receipt("phase-v2402-vertical-transport-recovery-closure")
    wrapper.bound_git(base, recovery, recovery_receipt)
    state = base.read(recovery)["corrected_assignments"]
    assert state[NORTH] == {"DWA": "unexecuted", "MPPI": "unexecuted",
                            "RP-CCR-GUIDED": "safety_refusal", "RPP": "safety_refusal"}
    assert state[SOUTH] == dict.fromkeys(METHODS, "unexecuted")
    hashes = base.read(old_source)["files"]
    for name, sha in hashes.items():
        assert wrapper.digest(record, ROOT / name) == sha, name
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    paths = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")]
    paths += [recovery, recovery_receipt, old_source, old_receipt, PRIOR / "QUEUE.once"]
    for name in ("TASKS.json", "BUILD.json"):
        p = OUT / name
        record.save(p, (PRIOR / name).read_bytes())
        paths.append(p)
    for route in (NORTH, SOUTH):
        target = OUT / route
        target.mkdir()
        reference = PRIOR / route / "REFERENCE"
        (target / "REFERENCE").symlink_to(os.path.relpath(reference.resolve(), target), target_is_directory=True)
        pair = target / "PAIR_READBACK.json"
        record.save(pair, (PRIOR / route / pair.name).read_bytes())
        paths.append(pair)
    source = OUT / "SOURCE_READBACK.json"
    with base.locks():
        record.sync(paths, "Freeze the six unused expanded-grid static assignments")
        current = record.readback(paths)
        for name, sha in current["files"].items():
            assert hashes.setdefault(name, sha) == sha, name
        record.save(source, record.transport.encoded({"commit": current["commit"], "files": hashes}))
    entry = OUT / "ENTRY"
    (entry / "drive").mkdir(parents=True)
    record.save(entry / "drive/RESULT.json", record.transport.encoded({
        "recovered_RPP_release": base.read(recovery)["rpp_release_id"], "new_physical_steps": 0,
    }))
    receipt = helper.publish(base, "source", entry, [*paths, source])

    # Preserve the original runner's 2 GiB bound by accounting for both scopes.
    original = helper.load(EXP / "v2395_vertical_static_comparison/dispatch.py")
    original.OUT = OUT

    class CombinedStorage:
        @staticmethod
        def check_output(command, **kwargs):
            sizes = subprocess.check_output([*command, str(PRIOR)], **kwargs).splitlines()
            return str(sum(int(line.split()[0]) for line in sizes))

    original.subprocess = CombinedStorage
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        original.METHODS = ("DWA", "MPPI")
        inputs = [source, OUT / "TASKS.json", HERE / "PROTOCOL.md", receipt]
        if original.run_route(base, helper, NORTH, state[NORTH], inputs, deadline):
            original.METHODS = METHODS
            original.run_route(base, helper, SOUTH, state[SOUTH], inputs, deadline)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(state))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "directions": state, "new_formal_tasks": 0, "original_v2400_exit": 1,
    }))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", OUT / "OWNED_CHILD", receipt])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
