"""Check the paired SCCR input and both forward-call boundaries with saved values."""

from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, DecisionTimeout
from experiments.v2907_sccr_direct_pair.check_controller_binding import EPISODE, OUT, fixture
from experiments.v2907_sccr_direct_pair.check_sccr_memory import command_rows, expect_refusal
from experiments.v2907_sccr_direct_pair.controller_binding import CONTROLLER, bind_controller
from experiments.v2907_sccr_direct_pair.observation import FEATURES, ORIGINAL, ROOT, bind_assembler
from experiments.v2907_sccr_direct_pair.policy_input import SCCRPolicyInput
from experiments.v2907_sccr_direct_pair.sccr_memory import SCCRCommandMemory


class SavedActor:
    def __init__(self):
        self.calls = []

    def expect(self, tick, features, action):
        self.tick = tick
        self.features = np.asarray(features, dtype=np.float32)
        self.action = np.asarray(action, dtype=np.float32)

    def predict_component(self, features, *, receipt_id):
        assert receipt_id == str(self.tick) and np.array_equal(features, self.features)
        self.calls.append((self.tick, len(features)))
        return self.action.copy()


def capture(source, saved, previous, budget, *, qualified=True):
    packet, receipt = saved["sensor_packet"], saved["receipt"]
    return source.capture(receipt["packet"], receipt["scan"], {name: packet[name] for name in FEATURES},
                          packet["wp_index"], previous, pair_sensor_qualified=qualified, budget=budget)


def main():
    assert os.sched_getaffinity(0) == {0}
    rehearsal = json.loads((OUT / "PAIRED_CONTROLLER_REHEARSAL.json").read_bytes())
    source_hashes = rehearsal["source_sha256"]
    assembler_sha = source_hashes[str(ORIGINAL.relative_to(ROOT))]
    assemble = bind_assembler(assembler_sha)
    controller = bind_controller(source_hashes[str(CONTROLLER.relative_to(ROOT))], assembler_sha)
    frames, input_hashes = {}, {}
    for name, expected in rehearsal["input_sha256"].items():
        if not Path(name).name.startswith("SCCR_UNION_"):
            continue
        raw = (ROOT / name).read_bytes()
        assert sha256(raw).hexdigest() == expected
        row = json.loads(raw)
        frames[row["sensor_packet"]["native"]] = row
        input_hashes[name] = expected
    assert frames.keys() == {0, 5, 10}

    base, residual = SavedActor(), SavedActor()
    route = frames[0]["sensor_packet"]
    source = SCCRPolicyInput(EPISODE, route["goal_xy"], route["path_world"], assembler_sha256=assembler_sha,
                             base_actor=base, residual_actor=residual)
    memory = SCCRCommandMemory(controller(EPISODE))
    journal = []
    budget = DecisionBudget(clock=lambda: 0.)
    first = frames[0]
    expect_refusal(lambda: capture(source, first, memory.previous_action(), budget, qualified=False),
                   "lacks its qualifying source receipt")
    assert source.counts()["forward_attempts"] == 0
    for tick in sorted(frames):
        saved = frames[tick]
        expected = fixture(memory, saved, assemble)
        base.expect(tick, expected["assembly"]["phase6_107"], expected["assembly"]["base_action_2"])
        residual.expect(tick, expected["observation186"], saved["residual_action"])
        previous = memory.previous_action()
        record = capture(source, saved, previous, budget)
        for key in ("sensor_packet", "sensor_packet_sha256", "assembly", "observation186", "residual_action"):
            assert record[key] == expected[key]
        expect_refusal(lambda: capture(source, saved, previous, budget), "is repeated")
        proposal = memory.propose(record)
        assert proposal["origin_native"] == tick
        if tick < 10:
            journal.extend(command_rows(tick, 5, proposal["request"]))
            memory.commit_motion(frames[tick + 5]["receipt"]["packet"], proposal["token"], journal)
    memory.close()
    expected_calls = {"forward_attempts": 6, "forward_returns": 6, "inflight": None}
    assert source.counts() == expected_calls
    assert base.calls == [(0, 107), (5, 107), (10, 107)]
    assert residual.calls == [(0, 186), (5, 186), (10, 186)]

    memory = SCCRCommandMemory(controller(EPISODE))
    expected = fixture(memory, first, assemble)
    base, residual = SavedActor(), SavedActor()
    base.expect(0, expected["assembly"]["phase6_107"], expected["assembly"]["base_action_2"])
    short = SCCRPolicyInput(EPISODE, route["goal_xy"], route["path_world"], assembler_sha256=assembler_sha,
                            base_actor=base, residual_actor=residual)
    clock = iter((0., 0., 0., 61.))
    try:
        capture(short, first, memory.previous_action(), DecisionBudget(clock=clock.__next__))
    except DecisionTimeout:
        assert short.counts() == {"forward_attempts": 1, "forward_returns": 1, "inflight": None}
        assert residual.calls == []
    else:
        raise AssertionError("The residual callback was allowed beyond the shared decision deadline")
    memory.close()

    print(json.dumps({
        "status": "SCCR_POLICY_INPUT_AND_FORWARD_ORDER_VERIFIED_OFFLINE",
        "scope": "three saved sensor frames with recorded actor outputs supplied as callbacks",
        "matched_complete_observations": 3,
        "callback_counts": expected_calls,
        "unqualified_frame_and_same_tick_duplicates_rejected": 4,
        "shared_deadline_suppressed_residual_after_base_return": True,
        "actual_model_renderer_solver_or_vehicle_calls": 0,
        "heldout_outcomes_read": 0,
        "source_sha256": {**source_hashes, **{
            str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest()
            for path in (Path(__file__).resolve().with_name(name) for name in (
                "policy_input.py", "check_policy_input.py", "sccr_memory.py", "check_sccr_memory.py", "observation.py"))
        }},
        "input_sha256": input_hashes,
        "online_qualification": False,
    }, indent=2))


if __name__ == "__main__":
    main()
