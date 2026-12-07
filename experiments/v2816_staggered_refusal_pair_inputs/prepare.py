"""Bind archived input bytes and causal prefixes for two saved roots."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUTPUT = RUNS / Path(__file__).parent.name
SOURCE = RUNS / "v2813_staggered_common_delay_references"
LAYOUT = "north_staggered_opening_negative_offset"
ROOTS = {"positive": (8320, 471664629), "negative": (8290, 471666424)}
DRIVE_FILES = ("RESULT.json", "REFERENCE_CERTIFICATES.jsonl", "RECONSTRUCTED_CERTIFICATES.jsonl",
               "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
VEHICLE_FILES = ("SETUP.json", "NATIVE_TRACE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json",
                 "INITIAL_STATE.npz", "CONTACTS.json.gz", "scene_model.mjb")
PUBLIC_PACKET = ("native_tick", "time", "xy", "yaw", "ranges")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def read_indexes():
    assert os.sched_getaffinity(0) == {5}
    base = SimpleNamespace(**runpy.run_path(str(ROOT / "experiments/v2323_global_static_pair/dispatch.py")))
    indexer = runpy.run_path(str(ROOT / "experiments/v2434_b_factorial_certificate/dispatch.py"))
    transport = base.record.transport
    token = transport.run([str(transport.GH), "auth", "token"]).stdout.decode().strip()
    indexes = {}
    for phase, (_, release_id) in ROOTS.items():
        label = f"{LAYOUT}_{phase}_axis_limit".replace("_", "-")
        receipt = RUNS / f"phase-v2813-staggered-common-delay-references-{label}-physical-20261206-transport/REMOTE_CLOSURE.json"
        proof = read(receipt)
        assert proof["release_id"] == release_id
        indexes[phase] = {
            "files": indexer["indexed_members"](base, receipt, token),
            "index_sha256": proof["index_sha256"],
            "receipt": str(receipt.relative_to(ROOT)),
            "release_id": release_id,
        }
    OUTPUT.mkdir()
    write(OUTPUT / "RELEASE_INDEX_READBACK.json", indexes)


def prepare_fixtures():
    import numpy as np

    assert os.sched_getaffinity(0) == {6}
    indexes = read(OUTPUT / "RELEASE_INDEX_READBACK.json")
    fixtures = {}
    for phase, (tick, release_id) in ROOTS.items():
        drive = SOURCE / f"{LAYOUT}_{phase}_axis_limit" / "drive"
        vehicle = drive / "vehicle"
        paths = [*(drive / name for name in DRIVE_FILES), *(vehicle / name for name in VEHICLE_FILES)]
        files = {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in paths}
        index = indexes[phase]
        assert index["release_id"] == release_id
        assert all(index["files"][name] == sha for name, sha in files.items())
        reference = read(drive / "RESULT.json")
        assert reference["classification"] == "safety_refusal" and reference["passed"]
        assert reference["physical_steps"] - tick == reference["stop_native"] == 2200
        assert reference["bad_contacts"] == reference["replay_error"] == 0
        assert reference["minimum_clearance_m"] >= 0.15
        assert all(read(drive / name)["passed"] for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"))

        recorded = (drive / "REFERENCE_CERTIFICATES.jsonl").read_bytes()
        assert recorded == (drive / "RECONSTRUCTED_CERTIFICATES.jsonl").read_bytes()
        rows = [json.loads(line) for line in recorded.splitlines()]
        assert next(row for row in rows if row.get("kind") == "MOVE" and not row["proof"]["admitted"]) == rows[-2]
        refusal = rows[-2]
        proof = refusal["proof"]
        assert refusal["tick"] == rows[-1]["normal_native"] == tick
        assert refusal["outer"] == "causal" and proof["motion_native"] == 5
        assert proof["stop_native"] == 2200 and proof["required_m"] == 0.24353421020226934
        assert proof["actor_stop_m"] < proof["required_m"] and rows[-3]["proof"]["admitted"]

        with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
            packets = json.load(stream)
        published = [{key: row[key] for key in PUBLIC_PACKET} for row in packets if row["native_tick"] <= tick]
        assert [row["native_tick"] for row in published] == list(range(0, tick + 1, 5))
        packet = published[-1]
        with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
            assert trace["time"][tick - 1] == packet["time"]
            assert np.array_equal(trace["qpos"][tick - 1, :2], packet["xy"])
            state = {key: digest(trace[key][tick - 1].tobytes())
                     for key in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat")}
        assert all(row[1:3] == [0., 0.] and row[5] is False for row in read(vehicle / "BODY_COMMANDS.json")[tick:])
        prefix = json.dumps(published, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        fixtures[phase] = {"native_tick": tick, "clock_s": packet["time"], "causal_packets": len(published),
                           "causal_prefix_sha256": digest(prefix), "recorded_state_sha256": state,
                           "request": proof["request"], "motion_native": 5, "stop_native": 2200,
                           "index_sha256": index["index_sha256"], "release_id": release_id, "files": files}
    write(OUTPUT / "INPUT_READINESS.json", {"fixtures": fixtures, "new_model_steps": 0,
                                           "new_solver_calls": 0, "new_replay_steps": 0,
                                           "new_policy_predictions": 0, "new_assignments": 0})


if __name__ == "__main__":
    {"readback": read_indexes, "fixtures": prepare_fixtures}[sys.argv[1]]()
