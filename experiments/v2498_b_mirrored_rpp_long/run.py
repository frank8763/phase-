"""Submit one cold RPP proposal to the original long-duration choices."""
import json
import math

from dispatch import ARMS, CASE as KEY, EXP, ROOT, SITE, load as load_path

implementation = load_path(EXP / "v2485_b_opposite_native_feedback/run.py")
online, ref, entry = implementation.online, implementation.ref, implementation.entry
scoped, Gate, STOP = implementation.scoped, implementation.Gate, implementation.STOP
execute = implementation.execute


def load(name, path):
    return load_path(path)


def feedback(vehicle, gate, output, task, method, lower, upper, pivot, register):
    dense, views, base, driver = (
        implementation.dense, implementation.views, implementation.base, implementation.driver,
    )
    screen = dense.online.branch.screen
    start = vehicle.count
    assert start == 3045 and pivot["pulse_native"] == 2600 and len(lower) == len(upper) == 4801
    origin = base.current_origin(vehicle)

    def certify(length, command):
        states, controls, legal = views.rollout(screen, gate, origin, length, *command)
        lo, hi = lower[:len(states)], upper[:len(states)]
        assert len(lo) == len(hi) == len(states)
        static = float(screen.pose_values(gate.footprint, states[:, :3]).min() - .002)
        actor = float(screen.GEOMETRY.dynamic_lower(screen.motion_tracker, gate.footprint,
                                                   states[:, :3], lo, hi).min() - .002)
        safe = bool(legal and min(static, actor) >= screen.KERNEL.REQUIRED)
        distance = math.dist(states[-1, :2], task["goal_xy"])
        heading = abs(math.remainder(states[-1, 2] - task["goal_yaw"], math.tau))
        admitted = safe and (length == 0 or distance <= .45 and heading <= .15)
        if admitted and register is not None:
            register("feedback", length, states, min(static, actor), lo, hi)
        return {"admitted": admitted, "static_m": static, "actor_m": actor,
                "stop_native": STOP, "pulse_native": length, "predicted_goal_distance_m": distance,
                "predicted_goal_heading_rad": heading, "rollout_state_sha256": screen.digest(states),
                "rollout_ctrl_sha256": screen.digest(controls)}

    hold = certify(0, [0., 0.])
    if not hold["admitted"]:
        return implementation.covered_prefix_brake(vehicle, output, pivot["recovery_origin"],
                                                    "B_LIVE_ROOT_HOLD_REFUSED")
    packet = vehicle.scan()
    view = views.ControllerView(vehicle, packet, output)
    identity = driver.pilot.Solver.frontend_digest({"body": list(view.body()), "scan": view.scan()})
    domain = None
    native = None
    technical = None
    solver = None
    try:
        files = ref.read(entry.OUT / "SOURCE_READBACK.json")["files"]
        solver = driver.build_solver("RPP", task, view, output, files)
        speed, yaw, receipt = solver.solve(view, task["goal_xy"])
        assert receipt.get("receipt_sha256", identity) == identity and len(receipt["costmap_sha256"]) == 64
        native = {"command": [float(speed), float(yaw)], "request_sha256": identity,
                  "costmap_sha256": receipt["costmap_sha256"], "native_tick": start}
        domain = (math.isfinite(speed) and math.isfinite(yaw) and 0. <= speed <= .1
                  and abs(yaw) <= speed / 1.32 + 1e-12)
    except (OSError, RuntimeError) as error:
        if not str(error).startswith("RPP_REFUSED:"):
            technical = f"{type(error).__name__}: {error}"
    finally:
        if solver is not None:
            driver.close_solver(solver)

    selected = 0
    reason = "B_RPP_LONG_DOMAIN_OR_SOLVER_REFUSED"
    with (output / "NATIVE_DECISIONS.jsonl").open("x", buffering=1) as decisions:
        decisions.write(json.dumps({"type": "HOLD", "native": start, "certificate": hold}) + "\n")
        if domain:
            reason = "B_RPP_LONG_CERTIFICATE_REFUSED"
            for duration in (1600, 2100, 2600):
                proof = certify(duration, native["command"])
                accepted = proof["admitted"]
                decisions.write(json.dumps({"type": "APPLY" if accepted else "REFUSE",
                                            "native": start, **native, "certificate": proof}) + "\n")
                if accepted:
                    selected, reason = duration, "B_NATIVE_COMMON_HORIZON"
                    break
        stop = start + selected
        decisions.write(json.dumps({"type": "TERMINAL", "native": stop, "reason": reason,
                                    "technical": technical, "native_detail": native}) + "\n")
    with (output / "FEEDBACK_SPANS.jsonl").open("x") as spans:
        spans.write(json.dumps({"start": start, "end": stop + STOP, "kind": "feedback",
                                "origin": start, "pulse": selected}) + "\n")
    while vehicle.count < stop + STOP:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        command = native["command"] if vehicle.count < stop else [0., 0.]
        vehicle.step(*command, False)
    return stop, reason


implementation.feedback = feedback

if __name__ == "__main__":
    implementation.main()
