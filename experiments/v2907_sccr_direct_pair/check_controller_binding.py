"""Exercise the paired controller on saved sensors and explicit software journals."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np

from experiments.manual_four_lane.sccr_stop_transition import digest
from experiments.v2907_sccr_direct_pair.controller_binding import CONTROLLER, bind_controller
from experiments.v2907_sccr_direct_pair.observation import (
    FEATURES, ORIGINAL, PAIRED_PROOF, ROOT, bind_assembler, packet, shared_frame,
)


OUT = ROOT / "runs/v2907_sccr_direct_pair"
EPISODE = "V2907_SAVED_SENSOR_SOFTWARE_JOURNAL_FIXTURE"


def fixture(controller, saved, assembler):
    original = saved["sensor_packet"]
    receipt = saved["receipt"]
    blocks = {key: original[key] for key in FEATURES}
    frame = shared_frame(receipt["packet"], receipt["scan"], blocks)
    public = packet(frame, original["goal_xy"], original["path_world"], original["wp_index"],
                    controller.previous_action(), pair_sensor_qualified=True)
    base = np.asarray(saved["assembly"]["base_action_2"], dtype=np.float32)
    observation, parts = assembler(np, public, lambda _: base.copy())
    return {"sensor_packet": public, "sensor_packet_sha256": digest(public),
            "receipt": receipt, "assembly": parts, "observation186": observation.tolist(),
            "residual_action": saved["residual_action"], "model_counts": saved["model_counts"],
            "software_fixture_only": "recorded actor outputs supplied as stubs"}


def main():
    assert os.sched_getaffinity(0) == {0}
    observation = json.loads((OUT / "OBSERVATION_CHECK.json").read_bytes())["source_and_input_sha256"]
    source = json.loads((OUT / "CPU0_CONTROLLER_BINDING.json").read_bytes())["rows"]
    controller_sha = next(row["sha256"] for row in source if row["path"] == str(CONTROLLER.relative_to(ROOT)))
    assembler_sha = observation[str(ORIGINAL.relative_to(ROOT))]
    controller_factory = bind_controller(controller_sha, assembler_sha)
    assembler = bind_assembler(assembler_sha)
    saved = {}
    for name, expected in observation.items():
        if Path(name).name not in ("SCCR_UNION_000000.json", "SCCR_UNION_000005.json", "SCCR_UNION_000010.json"):
            continue
        raw = (ROOT / name).read_bytes()
        assert sha256(raw).hexdigest() == expected
        row = json.loads(raw)
        saved[row["sensor_packet"]["native"]] = row
    assert sorted(saved) == [0, 5, 10]

    controller = controller_factory(EPISODE)
    records = []
    for tick in [0, 5, 10]:
        record = fixture(controller, saved[tick], assembler)
        proposal = controller.propose(record, episode_id=EPISODE)
        assert proposal["origin_native"] == tick and proposal["physical_authority"] is False
        assert proposal["request"][:2] != [0., 0.]
        records.append({"native": tick, "previous_virtual_action": record["sensor_packet"]["previous_body_command"],
                        "proposal_sha256": digest(proposal), "observation_sha256": digest(record["observation186"])})
        if tick < 10:
            software_rows = [{"episode_id": EPISODE, "before_native": before, "request": proposal["request"].copy(),
                              "applied": True} for before in range(tick, tick + 5)]
            result = controller.commit(saved[tick + 5]["receipt"]["packet"], episode_id=EPISODE,
                                       token=proposal["token"], applied_rows=software_rows)
            assert result["commit"]["applied_prefix_sha256"] == digest(software_rows)
            assert result["virtual_action"] == proposal["virtual"]
    assert controller.proposals == 3 and controller.commits == 2
    assert all(row["previous_virtual_action"] != [0., 0.] for row in records[1:])

    rejected = {}
    for case in ("legacy_proof_only", "wrong_observation"):
        trial = controller_factory(EPISODE)
        record = deepcopy(fixture(trial, saved[0], assembler))
        if case == "legacy_proof_only":
            proof = record["sensor_packet"]["producer_proof"]
            del proof[PAIRED_PROOF]
            proof["equal_availability_all_ten_methods"] = True
            record["sensor_packet_sha256"] = digest(record["sensor_packet"])
        else:
            record["observation186"][0] += .01
        try:
            trial.propose(record, episode_id=EPISODE)
        except (KeyError, ValueError) as error:
            expected = (KeyError, PAIRED_PROOF) if case == "legacy_proof_only" else (
                ValueError, "FULL_POLICY_INPUT_ARITHMETIC_MISMATCH")
            assert (type(error), *error.args) == expected and trial.poisoned
            rejected[case] = expected[1]
        else:
            raise AssertionError(f"Unexpected proposal acceptance for {case}")

    checked = dict(status="SAVED_SENSORS_PAIRED_CONTROLLER_BINDING_VERIFIED_OFFLINE",
                   proposals=records, software_commits=controller.commits, rejected=rejected,
                   prerecorded_actor_outputs_supplied_as_stubs=True, command_journal_is_a_software_fixture=True,
                   new_vehicle_steps=0, new_actor_or_renderer_calls=0, heldout_outcomes_read=0,
                   online_qualification=False,
                   input_sha256=observation,
                   source_sha256={str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest()
                                  for path in (Path(__file__).resolve(), Path(__file__).with_name("controller_binding.py"),
                                               CONTROLLER, ORIGINAL)})
    with (OUT / "PAIRED_CONTROLLER_REHEARSAL.json").open("x") as stream:
        json.dump(checked, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
