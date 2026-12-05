"""Compare actual command and state prefixes before the causal intervention."""
import fcntl
import gzip
import json

import numpy as np


def main(run):
    root, out, read = run.ROOT, run.OUT, run.ref.read
    short, long = (out / run.KEY / name / "drive" for name in ("SHORT", "LONG"))
    arms = (short, long)
    summary = [read(path / "RESULT.json") for path in arms]
    for path in arms:
        for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
            assert read(path / f"{name}.json")["passed"], (path, name)
    with (root / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        root / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        vehicle = [path / "vehicle" for path in arms]
        assert len({read(path / "SETUP.json")["model_sha256"] for path in (*vehicle, run.REFERENCE / "vehicle")}) == 1
        with np.load(vehicle[0] / "INITIAL_STATE.npz", allow_pickle=False) as left, np.load(
            vehicle[1] / "INITIAL_STATE.npz", allow_pickle=False
        ) as right:
            assert left.files == right.files
            assert all(np.array_equal(left[key], right[key]) for key in left.files)
        first, second = [read(path / "BODY_COMMANDS.json") for path in vehicle]
        shared = min(len(first), len(second))
        delta = next((i for i in range(shared) if first[i] != second[i]), None)
        cert_path = long / "LONG_CERTIFICATE.json"
        trigger = read(cert_path)["native_tick"] if cert_path.is_file() else None
        assert delta == trigger
        assert delta is not None or len(first) == len(second)
        prefix = delta if delta is not None else shared
        assert prefix > 0
        assert len(first) == summary[0]["actual_native"] and len(second) == summary[1]["actual_native"]
        with np.load(vehicle[0] / "NATIVE_TRACE.npz", allow_pickle=False) as left, np.load(
            vehicle[1] / "NATIVE_TRACE.npz", allow_pickle=False
        ) as right:
            assert left.files == right.files
            assert all(np.array_equal(left[key][:prefix], right[key][:prefix]) for key in left.files)
        for name, count in (("CONTACTS", prefix+1), ("SENSORS", prefix//5+1)):
            with gzip.open(vehicle[0] / f"{name}.json.gz", "rt") as left, gzip.open(
                vehicle[1] / f"{name}.json.gz", "rt"
            ) as right:
                assert json.load(left)[:count] == json.load(right)[:count], name
    keys = ("actual_native", "normal_native", "stop_native", "development_pose_arrival", "termination",
            "goal_distance_m", "minimum_actual_clearance_m", "bad_contacts", "final_translation_speed_m_s")
    run.online.branch.write(out / "PAIR/drive/RESULT.json", {
        "passed": True, "model_and_full_initial_state_identical": True, "common_first_measurement": True,
        "exact_command_state_and_contact_prefix_native": prefix,
        "first_command_divergence_native": delta, "causal_trigger_native": trigger,
        "arms": {method: {key: result[key] for key in keys} for method, result in zip(("SHORT", "LONG"), summary)},
        "new_formal_tasks": 0,
    })
