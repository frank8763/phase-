"""Audit the frozen actor and oracle wait against the persisted native trace."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np


def audit(directory, task):
    result = json.loads((directory / "RESULT.json").read_text())
    setup = json.loads((directory / "vehicle/SETUP.json").read_text())
    assert setup["dynamic"] and not result["formal_task"]
    actor = setup["actor"]
    assert actor["phase_rad"] == task["phase"]
    for name, value in task["actor"].items():
        assert np.allclose(actor[name], value, atol=1e-12, rtol=0), name

    with np.load(directory / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        time = trace["time"]
        actor_xyz = trace["mocap_pos"][:, actor["mocap_id"]]
        assert np.array_equal(actor_xyz[:, 2], np.zeros(len(time)))
        phase = time * task["actor"]["omega_rad_s"] + task["phase"]
        anchor = np.array(task["actor"]["anchor_xy"])
        axis = np.array(task["actor"]["axis_xy"])
        amplitude = task["actor"]["amplitude_m"]
        ideal = anchor + np.sin(phase)[:, None] * amplitude * axis
        tracking_error = float(np.max(np.abs(actor_xyz[:, :2] - ideal)))
        assert tracking_error <= 1e-10
        initial_xy = anchor + np.sin(task["phase"]) * amplitude * axis
        all_xy = np.vstack([initial_xy, actor_xyz[:, :2]])
        speed = np.linalg.norm(np.diff(all_xy, axis=0), axis=1) / setup["dt"]
        maximum_speed = float(np.max(speed))
        assert maximum_speed <= actor["maximum_speed_m_s"] + 1e-8
        assert len(time) == result["actual_native"] == result["root_guard_native_count"]
        assert len(time) == result["normal_native"] + task["stop_native"]

    wait_ticks = round(task["oracle_wait_s"] / setup["dt"])
    commands = json.loads((directory / "vehicle/BODY_COMMANDS.json").read_text())
    assert len(commands) > wait_ticks
    assert all(row[1:3] == [0, 0] for row in commands[:wait_ticks])
    assert commands[wait_ticks][1] > 0
    with gzip.open(directory / "vehicle/SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    assert [scan["native_tick"] for scan in scans] == list(range(0, result["normal_native"], 5))
    hit = result["first_actor_detection"]
    if hit is not None:
        scan = scans[hit["native_tick"] // 5]
        assert scan["native_tick"] == hit["native_tick"]
        assert scan["time"] == hit["sim_time"]
        assert all(scan["ranges"][index] < 2.94 for index in hit["rays"])

    return {
        "passed": True, "formal_task": False, "oracle_wait_ticks": wait_ticks,
        "actual_pose_arrival": result["development_pose_arrival"],
        "actor_initial_range_to_center_m": float(np.linalg.norm(initial_xy - task["start_xy"])),
        "actor_position_max_error_m": tracking_error,
        "actor_max_native_speed_m_s": maximum_speed,
        "first_actor_detection": hit,
        "actual_native": len(time),
    }


if __name__ == "__main__":
    directory, tasks, name = sys.argv[1:]
    directory = Path(directory)
    task = json.loads(Path(tasks).read_text())["tasks"][name]
    try:
        report = audit(directory, task)
    except Exception as exc:
        report = {"passed": False, "formal_task": False,
                  "error_type": type(exc).__name__, "error": str(exc)}
        (directory / "ACTOR_AUDIT.json").write_text(json.dumps(report, indent=2) + "\n")
        raise
    (directory / "ACTOR_AUDIT.json").write_text(json.dumps(report, indent=2) + "\n")
