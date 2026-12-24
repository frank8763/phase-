"""Compare first root expansions and qualify one approximate profile per phase."""
import ctypes
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import EXP, GEOMETRY, LEGACY, OUT, PARENT, PROPOSER, ROOT, ROOTS, SCREEN, load


STOP = 2200
DURATIONS = (800, 400, 160, 80, 5)
ARRAY = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")


def library(path):
    native = ctypes.CDLL(str(path))
    native.expand.argtypes = [ARRAY, ARRAY, ARRAY, ARRAY, ctypes.c_int, ctypes.c_int,
                              ARRAY, ARRAY, ARRAY, ARRAY, ARRAY, ARRAY]
    native.expand.restype = ctypes.c_int
    return native


def expand(native, state, memory, limits, rates, params, cap):
    results = {}
    for label, speed in (("forward", .08), ("reverse", -.03), ("brake", 0.)):
        targets = np.linspace(-cap, cap, 5) if speed else np.zeros(1)
        count = len(targets)
        states, controls, memories = np.zeros((count, 8)), np.zeros((count, 4)), np.zeros((count, 5))
        code = native.expand(state, memory, targets, np.full(count, speed), count, 1,
                             limits, rates, params, states, controls, memories)
        results[label] = {"return_code": code, "targets_rad": targets.tolist(),
                          "first_controls": controls.tolist() if code == 0 else None}
        if code == 0:
            assert np.isfinite(states).all() and np.isfinite(controls).all()
            assert np.all(abs(controls - memory[:4]) <= .01 * rates + 1e-10)
            assert np.all(controls >= limits[:, 0] - 1e-10) and np.all(controls <= limits[:, 1] + 1e-10)
    return results


def propose(native, public, task, origin, state, memory, limits, rates, params):
    native.search.argtypes = [ARRAY, ARRAY, ARRAY, ARRAY, ARRAY, ARRAY, ctypes.c_int,
                              ARRAY, ctypes.c_int, ARRAY, ctypes.c_int, ctypes.c_double,
                              ctypes.c_double, ARRAY, ARRAY, ctypes.c_int, ctypes.c_double,
                              ctypes.c_double, ctypes.c_int, ARRAY, ctypes.POINTER(ctypes.c_int), ARRAY]
    native.search.restype = ctypes.c_int
    route = np.asarray(task["path"], dtype=np.float64)
    route[:, 0] += .3 * np.cos(route[:, 2])
    route[:, 1] += .3 * np.sin(route[:, 2])
    rectangles = np.ascontiguousarray(public["known"]["known_rectangles"], dtype=np.float64)
    circles = np.ascontiguousarray(public["known"]["known_circles"], dtype=np.float64)
    actions, stats, count = np.zeros((1000, 3)), np.zeros(5), ctypes.c_int()
    code = native.search(state, memory, limits, rates, params, rectangles, len(rectangles),
                         circles, len(circles), np.zeros((2, 16)), 0, .025, origin["sim_time"],
                         np.asarray(task["goal_xy"]), route, len(route), task["goal_yaw"],
                         60., 300000, actions, ctypes.byref(count), stats)
    rows = actions[:count.value].astype(int).tolist()
    return {"code": code, "expanded": int(stats[0]), "elapsed_s": float(stats[1]),
            "closest_m": float(stats[2]), "generated": int(stats[3]), "rejected": int(stats[4]), "actions": rows}


def moving_prefix(proposal):
    cap = math.atan(.6 / 1.32)
    targets = np.linspace(-cap, cap, 5)
    requests = []
    for action, length, _ in proposal["actions"]:
        if action >= 5:
            break
        assert 0 <= action < 5 and length > 0
        yaw_rate = .08 * math.tan(targets[action]) / .6
        requests.extend([(.08, yaw_rate)] * min(length, DURATIONS[0] - len(requests)))
        if len(requests) == DURATIONS[0]:
            break
    return np.asarray(requests, dtype=np.float64)


def evaluate(base, phase, tick, worker, modules, legacy, production, params):
    import policy

    _, dense, fixed, _ = modules
    committed = worker.committed
    folder = PARENT / f"{phase}-rp-ccr/drive/vehicle"
    setup = base.read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    task = base.read(GEOMETRY / "drive/RESULT.json")["phases"][phase]["forward_search"]["task"]
    old = SCREEN / "solvers" / phase
    old_input, = base.read(old / "profile/RPCCR_LIVE_INPUTS.json")
    old_rejection = base.read(old / "profile/RPCCR_LIVE_PROFILE_REJECTION.json")
    old_screen = base.read(SCREEN / "drive/RESULT.json")["phases"][phase]
    assert old_rejection["expanded"] == old_rejection["generated"] == 1
    assert old_rejection["rejected"] == 0 and not old_rejection["terminated_by_wall"]
    assert old_input["native_tick"] == tick and public == base.read(old / "inputs/SETUP.json")

    saved, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    assert len(commands) == tick
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    for row in commands:
        if saved.count % 5 == 0:
            saved.scan()
        saved.step(row[1], row[2], row[5])
    packet = saved.scan()
    assert packet == packets[-1] and saved.count == tick and saved.maximum_ctrl_error == 0.
    assert packet["time"] == trace["time"][-1] and list(saved.body()) == old_input["body"]
    origin = fixed.live_origin(saved, packet["time"])
    initial = fixed.rpccr_pose.initial(origin)
    assert list(initial["last_ctrl"]) == old_input["controller_memory"]["last_ctrl"]
    assert initial["integral"] == old_input["controller_memory"]["integral"]
    initial["state"][4] = origin["lateral_m_s"]
    state, memory = np.ascontiguousarray(initial["state"], dtype=np.float64), np.r_[initial["last_ctrl"], initial["integral"]]
    limits, rates = np.asarray(public["limits"]), np.asarray(public["slew_per_second"])

    paired = {"legacy": expand(legacy, state, memory, limits, rates, params, .42722137342572125),
              "production_approximate": expand(production, state, memory, limits, rates, params,
                                                .42722137342572125)}
    assert all(row["return_code"] == 1 for row in paired["legacy"].values()), paired
    proposal = propose(production, public, task, origin, state, memory, limits, rates, params)
    prefix = moving_prefix(proposal)

    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(actor, saved.sensor_rows)
    assert fault is None
    epoch = packet["time"]
    ages = np.arange(DURATIONS[0] + STOP + 1) * committed.shared.DT
    bounds = committed.shared.hull(actor, history, epoch, ages, worker.periodic, policy.union_belief)["periodic_history"]
    lower, upper = bounds
    field = policy.Gate(public).footprint
    standstill, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, origin,
                                         (lower[:STOP + 1], upper[:STOP + 1]))
    assert standstill == old_screen["standalone_brake"] and standstill["admitted"]
    distance = math.dist(saved.body()[:2], task["goal_xy"])
    tested, selected = [], None
    for duration in DURATIONS:
        if duration > len(prefix):
            continue
        requests = np.vstack((prefix[:duration], np.zeros((STOP, 2))))
        count = len(requests) + 1
        proof, _, predicted = committed.sequence_proof(fixed, worker.exact, public, policy, field, origin,
                                                        (lower[:count], upper[:count]), requests)
        progress = distance - math.dist(predicted[-1, :2], task["goal_xy"])
        row = {"motion_native": duration, "goal_progress_m": progress,
               "requests_sha256": committed.digest(requests), "proof": proof}
        tested.append(row)
        if selected is None and proof["admitted"] and progress >= .005:
            selected = row
            path = OUT / "drive" / f"{phase}-REQUESTS.json"
            base.record.save(path, base.record.transport.encoded(requests.tolist()))
    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    gap = float(np.maximum(0., np.maximum(lower - truth, truth - upper)).max())
    assert gap <= 1e-7
    return {"root_native": tick, "exact_measured_last_ctrl": memory[:4].tolist(), "first_expansions": paired,
            "old_search_rejection": old_rejection, "approximate_proposal": proposal,
            "standalone_brake": standstill, "checked": tested, "selected": selected,
            "actor_coverage_gap_m": gap}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for path, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
        worker = common.bind_worker()
        modules = worker.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        import rpccr_planner

        p = rpccr_planner.PARAMETERS
        params = np.asarray([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"], *p["speed_discrete"],
                             *p["lateral_discrete"], p["curvature_speed_coefficient"]])
        drive = OUT / "drive"
        drive.mkdir()
        legacy, production = library(LEGACY), library(PROPOSER)
        phases = {phase: evaluate(base, phase, tick, worker, modules, legacy, production, params)
                  for phase, tick in ROOTS.items()}
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "phases": phases, "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
