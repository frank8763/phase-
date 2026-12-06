"""Bind both held-seed physical outcomes before the analytic duration screen."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / HERE.name
WAVE = "phase-v2510-a-held-noise-commitment-analysis"
PARENT = RUNS / "v2506_a_held_noise_seed_transfer"
PARENT_WAVE = "phase-v2506-a-held-noise-seed-transfer"
READOUT = RUNS / "v2509_a_held_noise_verified_readout"
READOUT_WAVE = "phase-v2509-a-held-noise-verified-readout"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
ROOTS = {arm: (PARENT / arm, f"{PARENT_WAVE}-{arm}-physical") for arm in ARMS}
PREFIX_CODE = EXP / "v2469_dynamic_native_proposal_binding/run.py"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 2750
    marker = READOUT / "QUEUE_EXIT"
    while not marker.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", READOUT_WAVE]).returncode == 0
        time.sleep(8)
    assert marker.read_text().strip() == "0"
    assert (PARENT / "QUEUE_EXIT").read_text().strip() == "1"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("dispatch.py", "run.py", "PROTOCOL.md"))]

    def bind(path, tag, *, read=True):
        receipt = helper.receipt(tag)
        binding.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path) if read else path

    key = "phase-v2501-a-same-command-transfer-readout"
    prior = RUNS / "v2501_a_same_command_transfer/SOURCE_READBACK.json"
    archive_source = bind(prior, key)["files"]
    inherited = {name: sha for name, sha in archive_source.items() if name.startswith("experiments/")}
    assert inherited[str(PREFIX_CODE.relative_to(ROOT))] == binding.digest(record, PREFIX_CODE)
    summary = bind(READOUT / "drive/RESULT.json", READOUT_WAVE + "-readout")
    assert summary["recovered_original_summary"] and summary["source_queue_exit"] == 1
    task = bind(PARENT / "TASKS.json", PARENT_WAVE + "-measurement")["tasks"][CASE]
    assert task["seed"] == summary["registered_seed"] == 10060108 and task["stop_native"] == 2200
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    observed = {}
    for arm, (folder, tag) in ROOTS.items():
        outcome = dict(summary["arms"][arm])
        outcome["used_finish_native"] = None
        outcome["checkpoint_decisions"] = []
        observed[arm] = outcome
        if outcome["classification"] in ("technical_censor", "unexecuted"):
            continue
        drive = folder / CASE / "NAVIGATE/drive"
        result = bind(drive / "RESULT.json", tag)
        for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "PAIR_ENTRY_AUDIT"):
            assert bind(drive / f"{name}.json", tag)["passed"]
        assert result["full_stop_complete"] and result["stop_native"] == 2200
        assert result["bad_contacts"] == 0 and result["actual_native"] == outcome["physical_native"]
        journal = bind(drive / "ACTIVE_OBSERVATION.jsonl", tag, read=False)
        decisions = [row for line in journal.read_text().splitlines()
                     if (row := json.loads(line))["action"] == "FINISH"]
        assert [row["native"] for row in decisions] in ([], [3750], [3750, 4000])
        outcome["checkpoint_decisions"] = decisions
        used = [row for row in decisions if row["used"]]
        if not used:
            continue
        chosen, = used
        assert chosen["tracking_fault"] is None and chosen["certificate"]["admitted"]
        assert result["normal_native"] == chosen["native"] + 3400
        outcome["used_finish_native"] = chosen["native"]
        archive = indexer.indexed_members(base, helper.receipt(tag), token)
        for name in ("SETUP.json", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "INITIAL_STATE.npz",
                     "SENSORS.json.gz", "CONTACTS.json.gz"):
            path = drive / "vehicle" / name
            rel = str(path.relative_to(ROOT))
            assert binding.digest(record, path) == archive[rel]
            inherited[rel] = archive[rel]

    data = OUT / "OBSERVED.json"
    record.save(data, record.transport.encoded(observed))
    source.append(data)
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze held-seed A1 same-command comparison", proof, inherited)
    source.append(proof)
    if any(row["used_finish_native"] is not None for row in observed.values()):
        gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(saved)
        try:
            console = helper.invoke(base, "fixed", "preflight", 480)
        finally:
            with base.locks():
                assert not gate.exists()
                saved.rename(gate)
        source.append(console)
    else:
        output = OUT / "drive"
        output.mkdir()
        record.save(output / "RESULT.json", record.transport.encoded({
            "passed": True, "new_physical_steps": 0, "new_formal_tasks": 0, "histories": {},
            "source_physical_outcomes": observed,
        }))
    owner = OUT / "OWNED_CHILD"
    scores = OUT / "drive/MATCHED_PREFIX_SCORES.jsonl"
    receipt = helper.publish(base, "readout", OUT, [*source, *(p for p in (owner, scores) if p.is_file())])
    result = OUT / "drive/RESULT.json"
    binding.bound_git(base, result, receipt)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
