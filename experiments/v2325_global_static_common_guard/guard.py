"""Five-tick static admission backed by 2,200 predicted zero commands."""
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/v2296_rpccr_pose_goal"))
import rpccr_pose


class BrakeGate:
    def __init__(self, setup):
        self.setup = rpccr_pose.public_setup(setup)
        self.lib = rpccr_pose.library()
        self.limits = np.ascontiguousarray(self.setup["limits"], dtype=float)
        self.rates = np.ascontiguousarray(self.setup["slew_per_second"], dtype=float)
        known = self.setup["known"]
        self.rectangles = np.ascontiguousarray(known["known_rectangles"], dtype=float)
        self.circles = np.ascontiguousarray(known["known_circles"], dtype=float)
        p = rpccr_pose.PARAMETERS
        self.params = np.array([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"],
                                *p["speed_discrete"], *p["lateral_discrete"], p["curvature_speed_coefficient"]])

    def prove(self, packet, v, w):
        if not all(math.isfinite(x) for x in (v, w)) or not (0 <= v <= .1 and abs(w) <= v/1.32 + 1e-12):
            return {"accepted": False, "reason": "OUTSIDE_COMMON_DOMAIN", "request": [v, w]}
        target = math.atan(.6*w/v) if v else 0.
        action = {"kind": "move" if v else "wait", "gear": int(v > 0),
                  "target": target, "speed": v, "ticks": 5}
        states, controls, _, memory = rpccr_pose.predict(self.setup, packet, [action], tail=False)
        valid = (
            np.isfinite(states).all() and np.isfinite(controls).all()
            and np.all(np.abs(states[:, 3:6]) <= np.array([.13, .03, .16]))
            and np.all(controls >= self.limits[:, 0] - 1e-10)
            and np.all(controls <= self.limits[:, 1] + 1e-10)
        )
        geometry = self.rectangles, len(self.rectangles), self.circles, len(self.circles)
        motion = float(min(self.lib.static_pose(*state[:3], *geometry) for state in states))
        stop = float(self.lib.stop_lower(np.ascontiguousarray(states[-1]),
                     np.ascontiguousarray(memory[-1]), self.limits, self.rates, self.params, *geometry, 2200))
        return {"accepted": bool(valid and min(motion, stop) >= rpccr_pose.REQUIRED),
                "legal_predicted_states_controls": bool(valid), "request": [v, w],
                "motion_lower_m": motion, "stop_2200_lower_m": stop,
                "required_m": rpccr_pose.REQUIRED}


def origin(vehicle, time):
    tick = vehicle.count
    return {
        "native_tick": tick, "sim_time": time, "body_measured_at": time,
        "sent_at": time, "dynamic_discovered": False, "body": list(vehicle.body()),
        "steering": {"position": vehicle.d.qpos[[7, 9]].tolist(),
                     "velocity": vehicle.d.qvel[[6, 8]].tolist(), "native_tick": tick, "measured_at": time},
        "controller_memory": {"last_ctrl": vehicle.adapter.last.tolist(),
                              "integral": float(vehicle.adapter.integral)},
    }


class GuardedSolver:
    def __init__(self, nominal, vehicle, output):
        self.nominal = nominal
        self.gate = BrakeGate(json.loads((vehicle.out / "SETUP.json").read_text()))
        self.output = output / "COMMON_GUARD.jsonl"

    def solve(self, vehicle, goal):
        v, w, nominal = self.nominal.solve(vehicle, goal)
        packet = origin(vehicle, float(vehicle.d.time))
        first = self.gate.prove(packet, v, w)
        checks = [first]
        if not first["accepted"] and v > .03:
            checks.append(self.gate.prove(packet, .03, w * (.03/v)))
        chosen = next((item for item in checks if item["accepted"]), None)
        with self.output.open("a") as stream:
            stream.write(json.dumps({"origin": packet, "checks": checks,
                                    "accepted": chosen is not None}, allow_nan=False) + "\n")
        if chosen is None:
            raise RuntimeError("COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED")
        return *chosen["request"], nominal

    def close(self):
        if hasattr(self.nominal, "close"):
            self.nominal.close()
