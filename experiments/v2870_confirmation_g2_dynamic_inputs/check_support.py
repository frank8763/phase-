"""Check public support against every frozen draw without loading the plant."""

import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from public_support import FAMILIES, public_support, tracker_frame_box, tracker_frame_packet, world_frame_box


def main():
    assert os.sched_getaffinity(0) == {4}
    inputs.verify_design()
    layouts = inputs.read(inputs.DESIGN / "REGISTRATION.json")["layouts"]
    priors = {name: public_support(name) for name in FAMILIES}
    assert len(layouts) == 48
    margins = {}
    for layout in layouts:
        actor, family = layout["actor"], layout["family"]
        prior = priors[family]
        axis = prior["moving_axis"]
        assert actor["axis_xy"] == [float(i == axis) for i in range(2)]
        assert actor["radius_m"] == prior["actor_radius_m"]
        assert actor["maximum_speed_m_s"] <= prior["max_speed_m_s"]
        assert math.prod(prior["periodic_omega_bounds_rad_s"]) > 0
        assert prior["periodic_omega_bounds_rad_s"][0] <= actor["omega_rad_s"] <= prior["periodic_omega_bounds_rad_s"][1]
        width = [actor["amplitude_m"] * value for value in actor["axis_xy"]]
        margin = min(min(center - delta - low, high - center - delta)
                     for center, delta, low, high in zip(actor["anchor_xy"], width,
                         prior["center_lo_xy"], prior["center_hi_xy"], strict=True))
        assert margin >= -1e-12, layout["layout_id"]
        margins[layout["layout_id"]] = margin
    fixtures = {}
    for name in ("D101", "D301"):
        layout, = [row for row in layouts if row["layout_id"] == name]
        prior = priors[layout["family"]]
        lo, hi, axis = prior["center_lo_xy"], prior["center_hi_xy"], prior["moving_axis"]
        rotated = tracker_frame_box(lo, hi, axis)
        assert world_frame_box(*rotated, axis) == (tuple(lo), tuple(hi))
        packet = {"native_tick": 2200, "time": 22., "xy": layout["start_xy"],
                  "yaw": layout["start_yaw"], "ranges": list(range(32))}
        local = tracker_frame_packet(packet, axis)
        assert set(local) == set(packet)
        assert all(local[key] == packet[key] for key in ("native_tick", "time", "ranges"))
        dx, dy = math.cos(packet["yaw"]), math.sin(packet["yaw"])
        expected = (dx, dy) if axis == 1 else (-dy, dx)
        assert math.dist(expected, (math.cos(local["yaw"]), math.sin(local["yaw"]))) < 1e-12
        fixtures[name] = {"moving_world_axis": axis, "tracker_strip": rotated, "round_trip_exact": True}
    out = ROOT / "runs" / HERE.name
    out.mkdir(exist_ok=True)
    with (out / "SUPPORT_AUDIT.json").open("x") as stream:
        json.dump({"passed": True, "public_priors": priors, "layout_count": len(layouts),
                   "minimum_sweep_support_slack_m": min(margins.values()), "fixtures": fixtures,
                   "vehicle_steps": 0, "solver_calls": 0, "formal_assignments": 0}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
