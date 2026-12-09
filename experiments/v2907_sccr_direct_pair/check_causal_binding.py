"""Check the independent audit binding and its applied-clock checks offline."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2907_sccr_direct_pair.causal_audit import bind_plant_audit, verify_applied_transition, verify_timing
from experiments.v2907_sccr_direct_pair.check_timed_drive import SoftwareBackend, TASK
from experiments.v2907_sccr_direct_pair.decision_timing import DecisionTiming
from experiments.v2907_sccr_direct_pair.registered_inputs import RegisteredInputs
from experiments.v2907_sccr_direct_pair.stationary import zero_history
from experiments.v2907_sccr_direct_pair.timed_drive import DECISIONS, execute


ROOT = Path(__file__).resolve().parents[2]


def main():
    assert os.sched_getaffinity(0) == {6}
    pair = RegisteredInputs()
    source = ROOT / "runs/v2905_confirmation_heldout/SOURCE_READBACK.json"
    files = inputs.read(source)["files"]
    for task_id in ("D101_static", "S101_dynamic_A"):
        layout, task, _, _ = pair.bind(task_id, "RP-CCR")
        audit = bind_plant_audit(files, layout, task)
        captured = audit.__globals__["inputs"]
        assert captured.read(inputs.DESIGN / "REGISTRATION.json") == {"layouts": [layout]}
        assert captured.read(inputs.DESIGN / "TASKS.json") == {"tasks": [task]}
        assert audit.__globals__["PAIRED_DECISION_LIMIT"] == DECISIONS
        assert "PAIRED_DECISION_LIMIT" in audit.__code__.co_names

    class SoftwareClockBackend(SoftwareBackend):
        def advance(self, commands, *, segment, on_send=None, on_applied=None):
            def applied(count, journal):
                journal[-1][0] = self.now / 1e9
                on_applied(count, journal)

            super().advance(commands, segment=segment, on_send=on_send, on_applied=applied if on_applied else None)

    software = SoftwareClockBackend(wait=True)
    events = []
    timing = DecisionTiming(lambda: software.now)
    terminal = execute(software, TASK, "SCCR-CP", True, events.append, timing=timing)
    row = terminal["reaction"]["attempts"][-1]
    tick = row["origin_native"]
    sent = row["events"][-2]
    audited = verify_timing(terminal, events, software.journal, terminal["classification"])
    assert audited == {"timed_decisions": 3, "first_applied_native_tick": 2700}
    bad = deepcopy(software.journal)
    bad[tick][0] = (sent["monotonic_ns"] - 1_000_000) / 1e9
    try:
        verify_timing(terminal, events, bad, terminal["classification"])
    except AssertionError:
        pass
    else:
        raise AssertionError("An applied command preceding its send timestamp passed the independent check")

    start, end = {"native_tick": 0, "body": [0.] * 5, "sim_time": 0.}, {
        "native_tick": 2200, "body": [0.] * 5, "sim_time": 22.,
    }
    journal = software.journal
    stationary = zero_history("SCCR-software", "initial_prefix", start, end, journal[:2200])
    commit, action = verify_applied_transition("initial_prefix", stationary, journal, "SCCR-software", 0, 2200, None)
    assert commit == stationary["commit"] and action == [0., 0.]
    altered = deepcopy(stationary)
    altered["commit"]["applied_prefix_sha256"] = "0" * 64
    try:
        verify_applied_transition("initial_prefix", altered, journal, "SCCR-software", 0, 2200, None)
    except AssertionError:
        pass
    else:
        raise AssertionError("The independent reader accepted a changed applied history hash")

    paths = (Path(__file__).resolve(), Path(__file__).resolve().with_name("causal_audit.py"))
    print(json.dumps({
        "status": "INDEPENDENT_PAIRED_AUDIT_BINDING_VERIFIED_OFFLINE",
        "static_and_dynamic_source_bindings": 2,
        "qualified_fixture_and_new_layout_identity_checked": True,
        "software_clock_audit": audited,
        "early_applied_command_rejected": True,
        "forged_stationary_commit_rejected": True,
        "plant_audit_replays_and_new_models": 0,
        "heldout_outcomes_read": 0,
        "source_sha256": {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest() for path in paths},
    }, indent=2))


if __name__ == "__main__":
    main()
