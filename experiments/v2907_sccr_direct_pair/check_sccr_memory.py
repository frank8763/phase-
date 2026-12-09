"""Check original SCCR arithmetic and applied-command history on CPU0 software fixtures."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

from experiments.v2907_sccr_direct_pair.check_controller_binding import EPISODE, OUT, fixture
from experiments.v2907_sccr_direct_pair.controller_binding import CONTROLLER, bind_controller
from experiments.v2907_sccr_direct_pair.observation import ORIGINAL, ROOT, bind_assembler
from experiments.v2907_sccr_direct_pair.sccr_memory import SCCRCommandMemory


def at_tick(saved, tick):
    """Relabel the saved sensor values for an explicit software clock fixture."""
    row = deepcopy(saved)
    packet, scan = (row["receipt"][name] for name in ("packet", "scan"))
    packet.update(native_tick=tick, sim_time=.01 * tick)
    scan.update(native_tick=tick, time=packet["sim_time"])
    row["receipt"] = {"packet": packet, "scan": scan}
    return row


def command_rows(first, count, request):
    return [[.01 * tick, *request[:2], 0., 0., request[2]]
            for tick in range(first, first + count)]


def expect_refusal(call, message):
    try:
        call()
    except ValueError as error:
        assert message in str(error)
    else:
        raise AssertionError("Invalid SCCR history was accepted")


def matched_motion(controller_factory, assemble, saved):
    reference = controller_factory(EPISODE)
    bound = SCCRCommandMemory(controller_factory(EPISODE))
    journal = []
    for tick in (0, 5):
        record = fixture(bound, saved[tick], assemble)
        proposal = bound.propose(record)
        assert proposal == reference.propose(record, episode_id=EPISODE)
        rows = [{"episode_id": EPISODE, "before_native": index, "request": proposal["request"],
                 "applied": True} for index in range(tick, tick + 5)]
        journal.extend(command_rows(tick, 5, proposal["request"]))
        end = saved[tick + 5]["receipt"]["packet"]
        expected = reference.commit(end, episode_id=EPISODE, token=proposal["token"], applied_rows=rows)
        assert bound.commit_motion(end, proposal["token"], journal) == expected
        assert bound.memory() == reference.memory()

    prior = bound.previous_action(), bound.memory()
    record = fixture(bound, saved[10], assemble)
    proposal = bound.propose(record)
    assert proposal == reference.propose(record, episode_id=EPISODE)
    trial = bound._candidate
    assert trial.outer._phase14_targets() == [trial.outer, trial.leaf]
    assert trial.leaf is not bound._committed.leaf
    origin = record["receipt"]["packet"]
    expect_refusal(lambda: bound.reject(origin, proposal["token"], [*journal, journal[-1]]),
                   "unchanged measured origin")
    bound.reject(origin, proposal["token"], journal)
    assert (bound.previous_action(), bound.memory()) == prior
    expect_refusal(lambda: bound.propose(record), "already made")
    reference.close()
    bound.close()


def wait_and_stop(controller_factory, assemble, saved):
    bound = SCCRCommandMemory(controller_factory(EPISODE))
    sample = {tick: at_tick(saved[0], tick) for tick in (0, 2200, 2700, 2705, 4905)}
    roots = {tick: frame["receipt"]["packet"] for tick, frame in sample.items()}
    zero = [0., 0., False]
    journal = command_rows(0, 2200, zero)
    bound.advance_stationary("initial_prefix", roots[0], roots[2200], journal, authorized_advance=True)

    initial = bound.propose(fixture(bound, sample[2200], assemble))
    next_journal = journal + command_rows(2200, 500, zero)
    expect_refusal(lambda: bound.advance_stationary(
        "wait", roots[2200], roots[2700], next_journal, authorized_advance=True), "Resolve the current")
    bound.reject(roots[2200], initial["token"], journal)
    bound.advance_stationary("wait", roots[2200], roots[2700], next_journal, authorized_advance=True)
    assert bound.previous_action()["commit"]["end_native"] == 2700 and bound.memory() is None

    recovered = bound.propose(fixture(bound, sample[2700], assemble))
    assert recovered["origin_native"] == 2700
    journal = next_journal + command_rows(2700, 5, recovered["request"])
    bound.commit_motion(roots[2705], recovered["token"], journal)
    previous_memory = bound.memory()
    journal.extend(command_rows(2705, 2200, zero))
    bound.advance_stationary("complete_stop", roots[2705], roots[4905], journal, authorized_advance=True)
    assert bound.memory() == previous_memory
    previous = bound.previous_action()
    assert previous["virtual_action"] == zero[:2] and previous["commit"]["end_native"] == 4905
    after_stop = bound.propose(fixture(bound, sample[4905], assemble))
    assert after_stop["origin_native"] == 4905
    bound.close()


def invalid_motion(controller_factory, assemble, saved):
    bound = SCCRCommandMemory(controller_factory(EPISODE))
    proposal = bound.propose(fixture(bound, saved[0], assemble))
    journal = command_rows(0, 5, proposal["request"])
    journal[-1][5] = True
    expect_refusal(lambda: bound.commit_motion(saved[5]["receipt"]["packet"], proposal["token"], journal),
                   "applied journal differ")
    expect_refusal(lambda: bound.reject(saved[0]["receipt"]["packet"], proposal["token"], []), "POISONED")
    bound.close()


def main():
    assert os.sched_getaffinity(0) == {0}
    rehearsal = json.loads((OUT / "PAIRED_CONTROLLER_REHEARSAL.json").read_bytes())
    sources = rehearsal["source_sha256"]
    controller_sha = sources[str(CONTROLLER.relative_to(ROOT))]
    assembler_sha = sources[str(ORIGINAL.relative_to(ROOT))]
    controller = bind_controller(controller_sha, assembler_sha)
    assemble = bind_assembler(assembler_sha)
    saved, inputs = {}, {}
    for name, expected in sorted(rehearsal["input_sha256"].items()):
        if not Path(name).name.startswith("SCCR_UNION_"):
            continue
        raw = (ROOT / name).read_bytes()
        assert sha256(raw).hexdigest() == expected
        inputs[name] = expected
        frame = json.loads(raw)
        saved[frame["sensor_packet"]["native"]] = frame
    assert saved.keys() == {0, 5, 10}
    matched_motion(controller, assemble, saved)
    wait_and_stop(controller, assemble, saved)
    invalid_motion(controller, assemble, saved)
    source_files = ("sccr_memory.py", "check_sccr_memory.py", "observation.py", "stationary.py")
    print(json.dumps({
        "status": "SCCR_APPLIED_MEMORY_BINDING_VERIFIED_OFFLINE",
        "scope": "archived sensors and actor outputs, software command journals and software clocks",
        "matched_proposals": 3,
        "matched_motion_commits": 2,
        "rejection_preserved_committed_memory": True,
        "resumed_after_wait_and_complete_stop": True,
        "invalid_or_unresolved_transitions_rejected": 5,
        "input_sha256": inputs,
        "source_sha256": {**sources, **{
            str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest()
            for path in (Path(__file__).resolve().with_name(name) for name in source_files)
        }},
        "live_actor_renderer_solver_and_vehicle_calls": 0,
        "heldout_outcomes_read": 0,
        "online_qualification": False,
    }, indent=2))


if __name__ == "__main__":
    main()
