"""Independently bind V2907 native, raw sensor, policy and host-clock evidence."""

import ast
import gzip
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.manual_four_lane.sccr_stop_transition import digest
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import STOP_TICKS
from experiments.v2907_sccr_direct_pair.actor_binding import hash_file, verified_bytes
from experiments.v2907_sccr_direct_pair.metrics import LIMIT_NS, STAGE_ORDER, first_reaction
from experiments.v2907_sccr_direct_pair.observation import FEATURES, ORIGINAL, UNITS, bind_assembler
from experiments.v2907_sccr_direct_pair.registered_inputs import RegisteredInputs
from experiments.v2907_sccr_direct_pair.sensor_archive import match_prefix, read_frame, verify_tape
from experiments.v2907_sccr_direct_pair.sensor_source import DEPTH, depth_reducer
from experiments.v2907_sccr_direct_pair.stationary import PHASE_STEPS
from experiments.v2907_sccr_direct_pair.timed_drive import DECISIONS
from experiments.v2907_sccr_direct_pair.timing_accounting import measure


G3 = ROOT / "experiments/v2903_confirmation_g3_development_blocks"


def bind_plant_audit(files, layout, task):
    """Retain G3 physical checks and the causal forecast readback in the new scope."""
    static = task["condition"] == "static"
    source = G3 / ("static_audit.py" if static else "dynamic_audit.py")
    tree = ast.parse(verified_bytes(source, files), filename=str(source))
    variable = "tail" if static else "terminal"
    guard, = [node for node in ast.walk(tree) if isinstance(node, ast.Compare)
              and ast.unparse(node) == f"{variable}['decisions'] <= 24"]
    guard.comparators[0] = ast.copy_location(ast.Name(id="PAIRED_DECISION_LIMIT", ctx=ast.Load()),
                                             guard.comparators[0])
    namespace = {"__file__": str(source), "__name__": "v2907_bound_plant_audit", "PAIRED_DECISION_LIMIT": DECISIONS}
    exec(compile(tree, str(source), "exec"), namespace)

    def read(path):
        if path == inputs.DESIGN / "REGISTRATION.json":
            return {"layouts": [layout]}
        if path == inputs.DESIGN / "TASKS.json":
            return {"tasks": [task]}
        return inputs.read(path)

    namespace["inputs"] = SimpleNamespace(DESIGN=inputs.DESIGN, read=read, encode=inputs.encode,
                                          digest=inputs.digest, evaluator_inputs=inputs.evaluator_inputs)
    return namespace["main"]


def verify_timing(timing, events, commands, classification):
    attempts, reported = timing["decision_timing"], timing["reaction"]
    clocks, applied, by_tick = [], {}, {}
    for row in attempts:
        tick, stages = row["origin_native"], row["events"]
        events_seen = [item["event"] for item in stages]
        assert events_seen and tuple(events_seen) == STAGE_ORDER[:len(stages)]
        assert tick not in by_tick and all(item["native_tick"] == tick for item in stages)
        stamps = [item["monotonic_ns"] for item in stages]
        assert all(type(stamp) is int and stamp >= 0 for stamp in stamps)
        clocks.extend(stamps)
        if row["outcome"] == "applied":
            assert tuple(events_seen) == STAGE_ORDER and stamps[4] - stamps[0] <= LIMIT_NS
            sent_s, applied_s = stamps[4] / 1e9, stamps[-1] / 1e9
            command = commands[tick]
            assert sent_s - 1e-6 <= command[0] <= applied_s + 1e-6
            assert command[1] >= .005 and command[5] is False
            applied[tick] = command
        else:
            assert "first_nonzero_applied" not in events_seen
        by_tick[tick] = row
    assert clocks == sorted(clocks)
    events_by_kind = {kind: [row for row in events if row["kind"] == kind] for kind in ("motion", "wait")}
    assert list(applied) == [row["tick"] for row in events_by_kind["motion"]]
    assert [row["origin_native"] for row in attempts if row["outcome"] == "wait"] == [
        row["tick"] for row in events_by_kind["wait"]
    ]
    first_tick = next(iter(applied), None)
    departure = [row for row in attempts if first_tick is None or row["origin_native"] <= first_tick]
    assert departure == reported["attempts"] and reported.get("applied_command") == applied.get(first_tick)
    expected = None
    if departure:
        first_sensor = departure[0]["events"][0]
        final_stages = departure[-1]["events"][1:]
        expected = first_reaction([first_sensor, *final_stages], observation_complete=classification != "technical_censor")
    assert expected == reported["endpoint"]
    return {"timed_decisions": len(attempts), "first_applied_native_tick": first_tick}


def verify_applied_transition(segment, receipt, commands, episode, start, end, proposal):
    commit = receipt["commit"]
    assert commit["episode_id"] == episode and commit["origin_native"] == end - 5 and commit["end_native"] == end
    if segment == "motion":
        assert proposal is not None and proposal["origin_native"] == start and end == start + 5
        request, action = proposal["request"], proposal["virtual"]
        assert [row[1:3] for row in commands[start:end]] == [request[:2]] * 5
        assert commit["token"] == proposal["token"] and receipt["virtual_action"] == action
        assert receipt["units"] == UNITS and receipt["episode_id"] == episode
    else:
        evidence = receipt["evidence"]
        assert end == start + PHASE_STEPS[segment] and evidence["kind"] == segment
        assert evidence["episode_id"] == episode and evidence["origin_native"] == start and evidence["end_native"] == end
        assert all(row[1:3] == [0., 0.] for row in commands[start:end])
        assert evidence["actual_zero_commands_sha256"] == digest(commands[start:end])
        assert commit["token"] == digest(evidence)
        request, action = [0., 0., False], [0., 0.]
    prefix = [{"episode_id": episode, "before_native": tick, "request": request, "applied": True}
              for tick in range(end - 5, end)]
    assert commit["applied_prefix_sha256"] == digest(prefix)
    return commit, action


def verify_policy(tape, files, events, commands, episode):
    assemble = bind_assembler(files[str(ORIGINAL.relative_to(ROOT))])
    proposals, committed_tick, attempts = {}, 0, 0
    previous, virtual = None, [0., 0.]
    transitions = []
    with ZipFile(tape) as archive:
        for row in events:
            if row["kind"] == "sccr_proposal":
                tick, record = row["tick"], row["record"]
                observed, _ = read_frame(archive, tick)
                frame, supplied = observed["frame"], record["sensor_packet"]
                assert supplied["native"] == tick and supplied["producer_proof"]["shared_frame_sha256"] == digest(frame)
                assert record["receipt"]["scan"] == frame["scan"]
                assert record["sensor_packet_sha256"] == digest(supplied)
                assert all(frame["blocks"][name] == supplied[name] for name in FEATURES)
                proof = supplied["producer_proof"]
                assert tick == committed_tick and supplied["previous_body_command"] == virtual
                assert proof["episode_id"] == episode and proof["previous_action_commit"] == previous
                assert proof["previous_action_units"] == UNITS
                base = np.asarray(record["assembly"]["base_action_2"], dtype=np.float32)
                observation, parts = assemble(np, supplied, lambda _: base.copy())
                assert parts == record["assembly"] and observation.tolist() == record["observation186"]
                attempts += 2
                assert record["model_counts"] == {"forward_attempts": attempts, "forward_returns": attempts, "inflight": None}
                assert tick not in proposals
                proposals[tick] = row["proposal"]
            elif row["kind"] == "sccr_applied_memory":
                tick, receipt, segment = row["tick"], row["receipt"], row["segment"]
                previous, virtual = verify_applied_transition(
                    segment, receipt, commands, episode, committed_tick, tick, proposals.get(committed_tick))
                transitions.append((segment, tick))
                committed_tick = tick
    expected = [("initial_prefix", STOP_TICKS)]
    expected += [(row["kind"], row["end_tick"]) for row in events if row["kind"] in ("motion", "wait")]
    expected.append(("complete_stop", len(commands)))
    assert transitions == expected and committed_tick == len(commands)
    return {"independently_rebuilt_186_vectors": len(proposals), "paired_policy_forwards": attempts,
            "applied_memory_transitions": len(transitions)}


def main(drive):
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    scope = drive.parent
    settings = inputs.read(scope / "ARM.json")
    files = inputs.read(scope / "SOURCE_READBACK.json")["files"]
    task_id, method = settings["assignment_id"].split("__")
    layout, task, _, _ = RegisteredInputs().bind(task_id, method)
    anchor = ROOT / settings["prefix_anchor"] if settings["prefix_anchor"] else None
    bind_plant_audit(files, layout, task)(drive, anchor)
    tape = drive / "SHARED_SENSORS.zip"
    with gzip.open(drive / "vehicle/SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    reduction = depth_reducer(files[str(DEPTH.relative_to(ROOT))])
    frames = verify_tape(tape, scans, reduction)
    prefix = match_prefix(anchor.parent / "SHARED_SENSORS.zip", tape) if anchor else None
    with (drive / "DECISIONS.jsonl").open() as stream:
        events = [json.loads(line) for line in stream]
    commands = inputs.read(drive / "vehicle/BODY_COMMANDS.json")
    clock = inputs.read(drive / "TIMING.json")
    timing = verify_timing(clock, events, commands, events[-1]["classification"])
    accounting = measure(clock["decision_timing"], clock["task_wall_ns"], len(commands))
    policy = verify_policy(tape, files, events, commands, settings["assignment_id"]) if method == "SCCR-CP" else None
    mechanism_sha = None
    if settings["split"] == "qualification":
        from experiments.v2907_sccr_direct_pair.mechanism import decision_readout

        setup = inputs.read(drive / "vehicle/SETUP.json")
        diagnostic = decision_readout(drive, events, scans, method, settings["assignment_id"], setup)
        with (drive / "MECHANISM.json").open("xb") as stream:
            stream.write(inputs.encode(diagnostic))
        mechanism_sha = hash_file(drive / "MECHANISM.json")
    with (drive / "PAIR_AUDIT.json").open("xb") as stream:
        stream.write(inputs.encode({"passed": True, "independent_process": True, "raw_sensor_frames": frames,
                                    "shared_sensor_archive_sha256": hash_file(tape), "paired_prefix": prefix,
                                    "timing": timing, "time_accounting": accounting, "policy": policy,
                                    "mechanism_sha256": mechanism_sha}))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
