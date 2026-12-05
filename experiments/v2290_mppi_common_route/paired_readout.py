"""Summarize registered RPP/MPPI closed-loop common_02 evidence and plot paths."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2290_mppi_common_route"
RPP = ROOT / "runs/v2286_rpp_plan_retention"
PILOT = ROOT / "runs/v2282_paired_long_horizon/route_repair_common_02"


def read(path):
    return json.loads(path.read_text())


def method(path):
    drive = path / "drive"
    start = read(path / "entry/RESULT.json")["first_reply"]
    vehicle = drive / "vehicle"
    setup = read(vehicle / "SETUP.json")
    with np.load(vehicle / "INITIAL_STATE.npz", allow_pickle=False) as values:
        initial = values["state"].copy()
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as values:
        xy = values["qpos"][:, :2].copy()
        clearance = float(np.min(values["clearance"]))
    complete = (drive / "RESULT.json").exists()
    result = read(drive / ("RESULT.json" if complete else "FAILURE.json"))
    goal = np.asarray(setup["case"]["goal_xy"])
    summary = {
        "native_steps": len(xy), "goal_distance_m": float(np.linalg.norm(xy[-1] - goal)),
        "minimum_recorded_clearance_m": clearance, "whole_record": complete,
        "terminal": result.get("terminal", result.get("error")),
        "normal_steps": result.get("normal_native", len(xy)),
        "complete_stop_steps": result.get("stop_native", 0),
        "position_and_stop_endpoint": result.get("position_and_stop_endpoint", False),
        "heading_error_rad": result.get("heading_error_rad"),
        "bad_contacts": result.get("bad_contacts"),
        "successful_resumes": result.get("resumed"),
        "predicted_refusals": result.get("refusals"),
        "exact_replay": read(drive / "REPLAY.json") if (drive / "REPLAY.json").exists() else None,
        "whole_run_audit": read(drive / "INDEPENDENT_AUDIT.json")["passed"]
        if (drive / "INDEPENDENT_AUDIT.json").exists() else False,
        "recovery_audit": read(drive / "BRAKE_AUDIT.json") if (drive / "BRAKE_AUDIT.json").exists() else None,
    }
    return start, setup, initial, xy, summary


def main():
    a, b = method(RPP), method(OUT)
    start_a, setup_a, initial_a, xy_a, result_a = a
    start_b, setup_b, initial_b, xy_b, result_b = b
    actor_keys = ("mocap_id", "anchor_xy", "axis_xy", "omega_rad_s", "phase_rad",
                  "radius_m", "amplitude_m")
    same = {
        "identical_single_task": setup_a["case"] == setup_b["case"] and setup_a["seed"] == setup_b["seed"],
        "model_sha_equal": setup_a["model_sha256"] == setup_b["model_sha256"],
        "initial_native_state_exact": np.array_equal(initial_a, initial_b),
        "actor_motion_inputs_equal": all(setup_a["actor"][key] == setup_b["actor"][key]
                                         for key in actor_keys),
        "initial_receipt_sha_equal": start_a["receipt_sha256"] == start_b["receipt_sha256"],
        "initial_costmap_sha_equal": start_a["costmap_sha256"] == start_b["costmap_sha256"],
    }
    report = {"task": "common_02", "formal_task": False,
              "input_equivalence": same, "RPP": result_a, "MPPI": result_b}
    with (OUT / "PAIRED_READOUT.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)

    route = np.asarray(read(PILOT / "PUBLIC_ROUTE.json")["path"])
    center = route[:, :2] + 0.3 * np.column_stack((np.cos(route[:, 2]), np.sin(route[:, 2])))
    fig, ax = plt.subplots(figsize=(7.4, 4.6), layout="constrained")
    known = setup_a["known"]
    for x, y, hx, hy in known["known_rectangles"]:
        ax.add_patch(Rectangle((x-hx, y-hy), 2*hx, 2*hy, color="#d1d5db", linewidth=0))
    for x, y, radius in known["known_circles"]:
        ax.add_patch(Circle((x, y), radius, color="#d1d5db", linewidth=0))
    ax.plot(*center.T, color="#52525b", linestyle="--", linewidth=1.3, label="Public route")
    for label, xy, color in (("RPP", xy_a, "#126782"), ("MPPI", xy_b, "#b65b13")):
        ax.plot(*xy.T, color=color, linewidth=1.9, label=label)
        ax.scatter(*xy[-1], color=color, s=28, zorder=4)
    ax.scatter(*setup_a["case"]["goal_xy"], color="#18181b", marker="*", s=68, label="Goal")
    ax.set(xlim=(-5.0, 5.0), ylim=(-3.2, 1.5), aspect="equal",
           xlabel="World x (m)", ylabel="World y (m)", title="common_02 development trajectories")
    ax.legend(loc="upper left", frameon=False, ncol=2)
    fig.savefig(OUT / "COMMON_02_TRAJECTORIES.png", dpi=200)


if __name__ == "__main__":
    main()
