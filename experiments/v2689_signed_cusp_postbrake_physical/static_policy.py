"""Verify the exact original stopped prefix and append one protected block."""
import gzip
import json

import numpy as np

from dispatch import DRIVE, EXP, PARENT, PRIOR, load


base = load(EXP / PARENT.name / "static_policy.py", "phase_v2689_frozen_signed_policy")
frozen_reference, observation_hash, capture_policy = base.frozen_reference, base.observation_hash, base.capture_policy
STOP = 2200


def live_query(*unused):
    return None


def match_prefix(vehicle, journal):
    assert journal.read_bytes() == (DRIVE / "SIGNED_BLOCKS.jsonl").read_bytes()
    folder = DRIVE / "vehicle"
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as archived:
        for name in ("qpos", "qvel", "ctrl", "time"):
            observed = vehicle.trace[name][:vehicle.count] if hasattr(vehicle, "trace") else np.asarray([row[name] for row in vehicle.rows])
            assert np.array_equal(archived[name], observed), name
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        assert vehicle.sensor_rows == json.load(stream)
    original = json.loads((folder / "BODY_COMMANDS.json").read_text())
    assert original == json.loads(json.dumps(vehicle.commands[:vehicle.count]))
    if hasattr(vehicle, "contacts"):
        with gzip.open(folder / "CONTACTS.json.gz", "rt") as stream:
            assert json.load(stream) == json.loads(json.dumps(vehicle.contacts))


def execute(runner, capture, vehicle, setup, modules, journal, method, query, authority=None):
    import policy

    with (DRIVE / "NATIVE_REPLIES.jsonl").open() as source:
        def archived_reply(actual, packet, route, attempt):
            row = json.loads(source.readline())
            assert row["native"] == actual.count and row["attempt"] == attempt and row["route_index"] == route["cursor"]
            assert row["observation_sha256"] == observation_hash(packet)
            return row["response"]

        outcome = base.execute(runner, capture, vehicle, setup, modules, journal, method, archived_reply, authority)
        assert not source.readline()
    assert outcome["termination"] == "no_signed_progress_reply" and vehicle.count == 5440 and base.stopped(vehicle)
    match_prefix(vehicle, journal)
    qualified = runner.read(PRIOR / "drive/RESULT.json")
    assert qualified["native_tick"] == vehicle.count and qualified["bound_scan_sha256"] == observation_hash(vehicle.scan())
    proposal = qualified["variants"]["reverse_cusp_pose"]
    selected = next(row for row in proposal["certificates"] if row["selected_by_original_gate"])
    motion = selected["duration"]
    assert motion == 400
    wanted = np.vstack((base.signed_prefix(proposal["profile"], -1, motion), np.zeros((STOP, 2))))
    assert wanted.shape == (motion + STOP, 2)
    fixed, worker = modules[2], runner.worker
    public = worker.public_setup(setup)
    initial = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
    state = fixed.rpccr_pose.initial(initial)
    state["state"][4] = initial["lateral_m_s"]
    predictor = runner.committed.control.predictor(fixed, worker.exact, public, state)
    proof, poses = runner.certify(predictor, wanted, -1, policy.Gate(public).footprint, policy, public)
    root = vehicle.count
    with journal.open("a", buffering=1) as stream:
        capture.write(stream, {"kind": "postbrake_candidate", "native": root, "duration": motion, "proof": proof})
        if not proof["admitted"] or proof != selected["proof"]:
            classification = "safety_refusal" if not proof["admitted"] else "technical_censor"
            outcome.update(classification=classification, termination="postbrake_certificate_not_reproduced")
        else:
            if authority is not None:
                authority(root, root + len(wanted), (root, poses, proof))
            runner.committed.advance(vehicle, wanted)
            outcome["executed_gears"].append({"gear": -1, "motion_native": motion, "stop_native": STOP})
            outcome["motion_native"] += motion
            outcome.update(physical_steps=vehicle.count, termination="postbrake_continuation_complete")
        capture.write(stream, {"kind": "terminal", "native": vehicle.count, **outcome})
    return outcome
