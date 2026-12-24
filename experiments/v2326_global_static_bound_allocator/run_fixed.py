"""Use the previously gated runner with a predictor of its actual allocator."""
import ctypes as ct
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2326_global_static_bound_allocator"
HERE = Path(__file__).resolve().parent
PRIOR = ROOT / "experiments/v2325_global_static_common_guard"
TESTS = ROOT / "runs/v2323_global_static_pair/west_east_full/REFERENCE/drive/vehicle"
FAILED = ROOT / "runs/v2325_global_static_common_guard/west_east_full/RP-CCR-GUIDED/drive/vehicle"
sys.path.insert(0, str(PRIOR))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


import guard
import run_guarded as entry
from guard import rpccr_pose
prediction = load("v2326_frozen_python_response", ROOT / "experiments/v1044_curvature_speed_prediction/model.py")
production = load("v2326_actual_allocator", ROOT / "experiments/v856_nav2_foundation/vehicle_control.py")
state_0 = guard.origin


def read(path):
    return json.loads(path.read_text())


def live_origin(vehicle, time):
    packet = state_0(vehicle, time)
    yaw = packet["body"][2]
    packet["lateral_m_s"] = float(-vehicle.d.qvel[0]*math.sin(yaw) + vehicle.d.qvel[1]*math.cos(yaw))
    return packet


class ProductionGate(guard.BrakeGate):
    def __init__(self, setup):
        super().__init__(setup)
        build = read(OUT / "BUILD.json")
        path = ROOT / build["binary_path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == build["binary_sha256"]
        self.production = ct.CDLL(str(path)).production_certificate
        array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
        self.production.argtypes = [array, array, ct.c_double, array, array, array,
                                    array, ct.c_int, array, ct.c_int, ct.c_double, ct.c_double,
                                    array, ct.c_void_p]
        self.production.restype = ct.c_int

    def trace(self, packet, v, w, capture=False):
        input_state = rpccr_pose.initial(packet)
        input_state["state"][4] = packet["lateral_m_s"]
        state = np.ascontiguousarray(input_state["state"], dtype=float)
        last = np.ascontiguousarray(input_state["last_ctrl"], dtype=float)
        stats = np.zeros(3)
        data = np.zeros((2205, 12)) if capture else None
        pointer = data.ctypes.data if capture else None
        code = self.production(state, last, input_state["integral"], self.limits, self.rates,
                               self.params, self.rectangles, len(self.rectangles), self.circles,
                               len(self.circles), v, w, stats, pointer)
        return code, stats, data, input_state

    def prove(self, packet, v, w):
        if not all(math.isfinite(x) for x in (v, w)) or not (0 <= v <= .1 and abs(w) <= v/1.32+1e-12):
            return {"accepted": False, "reason": "OUTSIDE_COMMON_DOMAIN", "request": [v, w]}
        code, values, _, _ = self.trace(packet, v, w)
        motion, stop, legal = values
        return {"accepted": bool(code == 0 and legal and min(motion, stop) >= rpccr_pose.REQUIRED),
                "legal_predicted_states_controls": bool(code == 0 and legal), "request": [v, w],
                "motion_lower_m": float(motion), "stop_2200_lower_m": float(stop),
                "required_m": rpccr_pose.REQUIRED}


def measured_entry(scope, tick, request):
    setup = read(scope / "SETUP.json")
    commands = read(scope / "BODY_COMMANDS.json")
    with np.load(scope / "INITIAL_STATE.npz", allow_pickle=False) as initial, np.load(
        scope / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as trace:
        if tick == 0:
            p = {"body": [-4., -2., 0., 0., 0.], "lateral_m_s": 0.,
                 "steering": {"position": [0., 0.], "velocity": [0., 0.]},
                 "controller_memory": {"last_ctrl": [0.]*4, "integral": 0.}}
        else:
            q, qv, ctrl = [trace[name][tick-1] for name in ("qpos", "qvel", "ctrl")]
            yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
            integral = 0.
            for _, v, _, measured, _, stale in commands[:tick]:
                integral = 0. if stale or abs(v) < .005 else min(.4, max(-.4, integral+.01*(v-measured)))
            p = {"body": [*q[:2], yaw, qv[0]*math.cos(yaw)+qv[1]*math.sin(yaw), qv[5]],
                 "lateral_m_s": -qv[0]*math.sin(yaw)+qv[1]*math.cos(yaw),
                 "steering": {"position": q[[7, 9]], "velocity": qv[[6, 8]]},
                 "controller_memory": {"last_ctrl": ctrl[setup["actuator_ids"]], "integral": integral}}
    return setup, p, request


def preflight():
    fixtures = [(TESTS, 0, [.08, 0.]), (FAILED, 5, [.08, .0298]),
                (TESTS, 3000, [.08, .02]), (TESTS, 5500, [.03, -.02]),
                (TESTS, 8500, [.08, -.03]), (TESTS, 10480, [.08, 0.])]
    rows = []
    for scope, tick, command in fixtures:
        setup, packet, (v, w) = measured_entry(scope, tick, command)
        gate = ProductionGate(setup)
        code, _, observed, initial = gate.trace(packet, v, w, capture=True)
        assert code == 0
        engine = prediction.Predictor(gate.setup, initial, rpccr_pose.PARAMETERS)
        engine.adapter = prediction.base.Metadata.make(production.Adapter, gate.setup)
        engine.adapter.last = np.asarray(initial["last_ctrl"]).copy()
        engine.adapter.integral = initial["integral"]
        expected = np.array([np.concatenate(engine.step(v if i < 5 else 0., w if i < 5 else 0.))
                             for i in range(2205)])
        error = float(np.max(np.abs(observed - expected)))
        assert error <= 1e-8
        rows.append({"scope": str(scope.relative_to(ROOT)), "native_origin": tick,
                     "full_prediction_steps": len(expected), "numeric_error": error,
                     "previous_steer_targets": list(initial["last_ctrl"][:2]),
                     "outcome": gate.prove(packet, v, w)})
    assert rows[0]["outcome"]["accepted"]
    assert rows[1]["previous_steer_targets"][0] == rows[1]["previous_steer_targets"][1] != 0
    (OUT / "PRODUCTION_MODEL_QUALIFICATION.json").write_text(json.dumps({
        "passed": True, "physical_steps": 0, "trials": rows, "max_error": max(row["numeric_error"] for row in rows),
    }, indent=2) + "\n")
    print(json.dumps({"passed": True, "physical_steps": 0, "trials": len(rows)}))


if __name__ == "__main__":
    entry.OUT = OUT
    entry.BrakeGate = guard.BrakeGate = ProductionGate
    guard.origin = live_origin
    entry.diagnose_initial = preflight
    entry.main()
