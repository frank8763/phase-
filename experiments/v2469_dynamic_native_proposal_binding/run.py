"""Test native proposals under one common dynamic predictor."""
import gzip
import json
import math
import os
import sys
import time
from types import SimpleNamespace

import numpy as np

from dispatch import CASE, EXP, OUT, PARENT, ROOT, ROOTS, load

ROOT_TICK = 4000
STOP = 2200
METHODS = ("REFERENCE", "RPP", "DWA", "MPPI", "RP-CCR")


class RouteDWA:
    """Give the unchanged local proposal the same public route as other trackers."""

    def __init__(self, task, solver):
        self.solver = solver
        rear = np.asarray(task["path"])
        self.centers = rear[:, :2] + .3 * np.column_stack((np.cos(rear[:, 2]), np.sin(rear[:, 2])))
        self.arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(self.centers, axis=0), axis=1))]
        self.cursor = 0

    def solve(self, vehicle, goal):
        xy = np.asarray(vehicle.body()[:2])
        nearby = self.centers[self.cursor:self.cursor + 45]
        self.cursor += int(np.argmin(np.linalg.norm(nearby - xy, axis=1)))
        index = int(np.searchsorted(self.arc, self.arc[self.cursor] + .65))
        target = self.centers[index].tolist() if index < len(self.arc) - 1 else goal
        v, w, evidence = self.solver.solve(vehicle, target)
        evidence["public_route_cursor"] = self.cursor
        evidence["public_subgoal_xy"] = target
        return v, w, evidence



class ControllerView:
    """The solver sees a single current observation and only its standard state interface."""

    def __init__(self, vehicle, packet, out):
        self.body_value = tuple(float(v) for v in vehicle.body())
        self.packet = {key: packet[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}
        self.count, self.out = vehicle.count, out
        qpos = np.zeros(10)
        qvel = np.zeros(9)
        qpos[[7, 9]] = vehicle.d.qpos[[7, 9]]
        qvel[[6, 8]] = vehicle.d.qvel[[6, 8]]
        self.d = SimpleNamespace(time=float(packet["time"]), qpos=qpos, qvel=qvel)
        self.adapter = SimpleNamespace(last=vehicle.adapter.last.copy(), integral=float(vehicle.adapter.integral))

    def body(self):
        return self.body_value

    def scan(self):
        return {**self.packet, "xy": list(self.packet["xy"]), "ranges": list(self.packet["ranges"])}


def restore_root(policy, source, replay, directory):
    scope = directory / CASE / "NAVIGATE/drive"
    files = scope / "vehicle"
    setup = policy.ref.read(files / "SETUP.json")
    commands = policy.ref.read(files / "BODY_COMMANDS.json")
    with gzip.open(files / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    with np.load(files / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        files / "INITIAL_STATE.npz", allow_pickle=False
    ) as start:
        trace = {name: data[name] for name in ("qpos", "qvel", "ctrl")}
        vehicle = replay.SavedVehicle(trace, start["state"], scans, commands, setup)
        actor = source.actor_at(setup["actor"], data["time"])
        assert float(np.max(abs(actor - data["mocap_pos"][:, 0, :2]))) <= 1e-7
    vehicle.adapter = source.exact_adapter(policy.ref, setup)
    policy.dense.entry.OUT = directory
    gate = policy.dense.Gate(setup)
    history = []
    for tick in range(ROOT_TICK + 1):
        if tick % 5 == 0:
            packet = vehicle.scan()
            gate.observe(packet)
            prior = [-5., 5.]
            if gate.estimate is not None:
                cells = np.asarray(gate.estimate["outer_state_cells"])
                prior = [float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())]
            history.append(({key: packet[key] for key in ("xy", "yaw", "time", "ranges")}, prior))
        if tick < ROOT_TICK:
            command = commands[tick]
            vehicle.step(command[1], command[2], command[5])
    assert vehicle.count == ROOT_TICK and vehicle.maximum_ctrl_error == 0.
    finish, = [row for line in (scope / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()
               if (row := json.loads(line))["action"] == "FINISH" and row["native"] == ROOT_TICK]
    assert finish["used"] and finish["tracking_fault"] is None
    return vehicle, packet, setup, gate, history, finish["certificate"]


def rollout(screen, gate, origin, steps, speed, yaw):
    engine = screen.KERNEL.Predictor(screen.KERNEL.public_setup(gate.setup), origin, screen.KERNEL.PARAMETERS)
    engine.adapter = screen.ref.BASE.Metadata.make(screen.ref.PRODUCTION.Adapter, gate.setup)
    engine.adapter.last = np.asarray(origin["last_ctrl"]).copy()
    engine.adapter.integral = origin["integral"]
    states = np.empty((steps + STOP + 1, 8))
    controls = np.empty((steps + STOP, len(origin["last_ctrl"])))
    states[0] = engine.state
    for i in range(len(controls)):
        command = (speed, yaw, False) if i < steps else (0., 0., False)
        states[i + 1], controls[i] = engine.step(*command)
    limits = np.asarray(gate.setup["limits"])
    slew = .01 * np.asarray(gate.setup["slew_per_second"])
    legal = bool(np.isfinite(states).all() and np.isfinite(controls).all()
        and np.all(controls >= limits[:, 0] - 1e-10) and np.all(controls <= limits[:, 1] + 1e-10)
        and np.all(abs(np.diff(np.vstack([origin["last_ctrl"], controls]), axis=0)) <= slew + 1e-10)
        and np.all(np.max(abs(states[:, 3:6]), axis=0) <= [.13, .03, .16])
        and np.max(np.linalg.norm(states[-50:, 3:5], axis=1)) <= .03
        and np.max(abs(states[-50:, [5, 7]])) <= .03)
    return states, controls, legal


def score(screen, gate, origin, task, steps, command, lo, hi):
    states, controls, legal = rollout(screen, gate, origin, steps, *command)
    lo, hi = lo[:len(states)], hi[:len(states)]
    static = float(screen.pose_values(gate.footprint, states[:, :3]).min() - .002)
    actor = float(screen.GEOMETRY.dynamic_lower(screen.motion_tracker, gate.footprint, states[:, :3], lo, hi).min() - .002)
    floor = screen.KERNEL.REQUIRED
    distance = math.dist(states[-1, :2], task["goal_xy"])
    heading = abs(math.remainder(states[-1, 2] - task["goal_yaw"], math.tau))
    return {"action_native": steps, "stop_native": STOP, "static_m": static, "actor_m": actor,
            "legal_and_settled": legal, "common_safety_prediction_pass": legal and min(static, actor) >= floor,
            "terminal_pose_prediction_pass": distance <= .45 and heading <= .15,
            "predicted_goal_distance_m": distance, "predicted_goal_heading_rad": heading,
            "rollout_state_sha256": screen.digest(states), "rollout_ctrl_sha256": screen.digest(controls)}


def native_query(driver, manifest, method, task, vehicle, folder):
    driver.pilot.BRIDGE = ROOT / "runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so"
    solver = None
    start = time.monotonic()
    started = None
    try:
        solver = driver.build_solver(method, task, vehicle, folder, manifest)
        if method == "DWA":
            solver = RouteDWA(task, solver)
        started = time.monotonic()
        v, w, receipt = solver.solve(vehicle, task["goal_xy"])
        end = time.monotonic()
        command = [float(v), float(w)]
        valid = all(math.isfinite(value) for value in command) and 0. <= v <= .1 and abs(w) <= v / 1.32 + 1e-12
        return {"status": "in_domain" if valid else "command_domain_refusal", "command": command,
                "initialize_s": started - start, "solve_s": end - started,
                "native_receipt": {k: receipt[k] for k in ("native_command", "work", "costmap_sha256") if k in receipt}}
    except Exception as error:
        elapsed = time.monotonic() - start
        message = str(error)
        native = isinstance(error, RuntimeError) and message.startswith(("RPP_REFUSED:", "MPPI_REFUSED:",
                    "RPCCR_LIVE_PROFILE_REJECTED:"))
        return {"status": "native_refusal" if native else "technical_error", "detail": message,
                "error_type": type(error).__name__, "scope_elapsed_s": elapsed}
    finally:
        if solver is not None:
            driver.close_solver(solver)


def evaluate(policy, exact, replay, driver, manifest, task, label, directory):
    vehicle, packet, setup, gate, history, expected = restore_root(policy, exact, replay, directory)
    origin = policy.base.current_origin(vehicle)
    policy.dense.online.branch.PULSE = 3400
    predicted = policy.dense.base_certificate(gate, origin, packet["time"])
    settled = bool(policy.dense.online.rules.settled([row["qvel"] for row in
                   vehicle.rows[-policy.dense.online.rules.SETTLED_WINDOW:]]))
    proof, states, lower, upper = policy.refined_forecast(gate, task, history, packet["time"], predicted, settled)
    assert proof == expected and proof["admitted"] and len(states) == 3400 + STOP + 1
    truth = exact.actor_at(setup["actor"], packet["time"] + .01 * np.arange(len(states)))
    excess = np.min(np.max(np.maximum(lower - truth[:, None, :], truth[:, None, :] - upper), axis=2), axis=1)
    assert float(excess.max()) <= 1e-7
    screen = policy.dense.online.branch.screen
    nominal = score(screen, gate, origin, task, 3400, [policy.dense.online.rules.SPEED, 0.], lower, upper)
    assert nominal["rollout_state_sha256"] == proof["rollout_state_sha256"]
    assert nominal["rollout_ctrl_sha256"] == proof["rollout_ctrl_sha256"] and nominal["actor_m"] == proof["actor_m"]
    results = {}
    for method in METHODS:
        folder = OUT / "solvers" / label / method
        vehicle_dir = folder / "inputs"
        vehicle_dir.mkdir(parents=True)
        (vehicle_dir / "SETUP.json").write_text(json.dumps(gate.setup))
        view = ControllerView(vehicle, packet, vehicle_dir)
        row = native_query(driver, manifest, method, task, view, folder)
        if row["status"] == "in_domain":
            row["five_step_common_gate"] = score(screen, gate, origin, task, 5, row["command"], lower, upper)
            row["counterfactual_long_hold"] = score(screen, gate, origin, task, 3400, row["command"], lower, upper)
        results[method] = row
    return {"observed_position": [float(value) for value in vehicle.body()[:3]],
            "frozen_macro_certificate": proof, "native_proposals": results}


def main():
    assert sys.argv[1:] == ["registered", "screen"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    policy = load(EXP / "v2439_a_causal_paired_navigation/run.py")
    replay = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    driver = load(EXP / "v2330_static_terminal_alignment/paired_drive.py")
    sys.path.insert(0, str(driver.OLD))
    with locks():
        manifest = policy.ref.read(OUT / "SOURCE_READBACK.json")["files"]
        assert all(policy.dense.online.branch.sha(ROOT / key) == digest for key, digest in manifest.items())
        task = policy.ref.read(PARENT / "TASKS.json")["tasks"][CASE]
        results = {label: evaluate(policy, exact, replay, driver, manifest, task, label, directory)
                   for label, (directory, _) in ROOTS.items()}
    (OUT / "drive").mkdir()
    policy.dense.online.branch.write(OUT / "drive/RESULT.json", {
        "completed": True, "new_physical_steps": 0, "new_formal_tasks": 0,
        "root_native_tick": ROOT_TICK, "root_results": results,
    })


if __name__ == "__main__":
    main()
