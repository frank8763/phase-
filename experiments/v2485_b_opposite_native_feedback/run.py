"""Give the native B policy one live causal update on its first safety rejection."""
import json
import math
import os
import sys

from dispatch import ARMS, CASE as KEY, EXP, HERE, OUT, REFERENCE, ROOT, SITE, load as load_path


def load(name, path):
    return load_path(path)


dense = load_path(EXP / "v2390_dense_causal_prospective/run.py")
standard = dense.original
online, ref, entry, base = standard.online, standard.ref, standard.entry, standard.base
standard.OUT, standard.PARENT, standard.HERE, standard.ARMS = OUT, REFERENCE, HERE, ARMS
scoped = standard.scoped
Gate = dense.Gate
STOP = 2200
views = load_path(EXP / "v2469_dynamic_native_proposal_binding/run.py")
driver = load_path(EXP / "v2330_static_terminal_alignment/paired_drive.py")
driver.pilot.BRIDGE = ROOT / "runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so"
original_execute = standard.execute


def execute(vehicle, gate, output, task, method, register=None):
    """Preserve the original entry and intercept immediately before long actuation."""
    assert method in ARMS
    gate.task = task
    online.branch.PULSE = dense.PULSES[0]
    saved = {}
    original_write, original_cert = online.branch.write, online.branch.certificate

    class AtCommitment(Exception):
        pass

    def capture(gate, origin, clock):
        value = dense.certificate(gate, origin, clock)
        if value[0]["admitted"]:
            saved["tube"] = value
        return value

    def write(path, payload):
        original_write(path, payload)
        if path.name == "LONG_CERTIFICATE.json":
            raise AtCommitment

    online.branch.certificate, online.branch.write = capture, write
    try:
        try:
            return original_execute(vehicle, gate, output, task, "LONG")
        except AtCommitment:
            proof, _, lower, upper = saved["tube"]
            assert proof["admitted"] and len(lower) == len(upper) == proof["pulse_native"] + STOP + 1
    finally:
        online.branch.certificate, online.branch.write = original_cert, original_write
    attempts = (output / "LONG_ATTEMPTS.jsonl").read_text().splitlines()
    pivot = json.loads(attempts[-1])
    expected = ref.read(entry.OUT / "EXPECTED_CAUSAL_ROOT.json")
    if pivot["native_tick"] != expected["native_tick"] or ref.read(output / "LONG_CERTIFICATE.json") != expected:
        return covered_prefix_brake(vehicle, output, pivot["recovery_origin"], "B_LIVE_CERTIFICATE_CHANGED")
    return feedback(vehicle, gate, output, task, method, lower, upper, pivot, register)


def covered_prefix_brake(vehicle, output, brake_origin, reason):
    start = vehicle.count
    end = brake_origin + STOP
    assert start <= end
    with (output / "FEEDBACK_SPANS.jsonl").open("x") as stream:
        stream.write(json.dumps({"start": start, "end": end, "kind": "prefix"}) + "\n")
    with (output / "NATIVE_DECISIONS.jsonl").open("x") as stream:
        stream.write(json.dumps({"type": "TERMINAL", "native": start, "reason": reason,
                                 "technical": reason if reason == "B_LIVE_CERTIFICATE_CHANGED" else None,
                                 "native_detail": None}) + "\n")
    while vehicle.count < end:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(0., 0., False)
    return brake_origin, reason


def feedback(vehicle, gate, output, task, method, envelope_lo, envelope_hi, pivot, register):
    screen = dense.online.branch.screen
    start = vehicle.count
    end_feedback = start + pivot["pulse_native"]
    tube_start = start
    assert len(envelope_lo) == end_feedback - start + STOP + 1
    original = None
    if register is not None:
        drive = entry.OUT / KEY / method / "drive"
        original = [json.loads(line) for line in (drive / "NATIVE_DECISIONS.jsonl").read_text().splitlines()]
    recorded = {row["native"]: row for row in original or () if row["type"] in ("APPLY", "REFUSE")}
    terminal_row = next((row for row in original or () if row["type"] == "TERMINAL"), None)
    solver, refresh_tried = None, False

    def certify(length, command):
        tick = vehicle.count
        origin = base.current_origin(vehicle)
        states, controls, legal = views.rollout(screen, gate, origin, length, *command)
        offset = tick - tube_start
        lo, hi = (tube[offset:offset+len(states)] for tube in (envelope_lo, envelope_hi))
        assert len(lo) == len(hi) == len(states)
        static_m = float(screen.pose_values(gate.footprint, states[:, :3]).min() - .002)
        actor_m = float(screen.GEOMETRY.dynamic_lower(screen.motion_tracker, gate.footprint, states[:, :3],
                                                      lo, hi).min() - .002)
        proof = {"admitted": bool(legal and min(static_m, actor_m) >= screen.KERNEL.REQUIRED),
                 "static_m": static_m, "actor_m": actor_m, "stop_native": STOP, "pulse_native": length,
                 "rollout_state_sha256": screen.digest(states), "rollout_ctrl_sha256": screen.digest(controls)}
        if proof["admitted"] and register is not None:
            register("feedback", length, states, min(static_m, actor_m), lo, hi)
        return tick, length, proof

    def signature(view):
        return driver.pilot.Solver.frontend_digest({"body": list(view.body()), "scan": view.scan()})

    def native(view):
        nonlocal solver
        if solver is None:
            manifest = ref.read(entry.OUT / "SOURCE_READBACK.json")["files"]
            solver = driver.build_solver(method.upper(), task, view, output, manifest)
            if method == "dwa":
                solver = views.RouteDWA(task, solver)
        speed, yaw, receipt = solver.solve(view, task["goal_xy"])
        return [float(speed), float(yaw)], receipt.get("receipt_sha256", signature(view)), receipt.get("costmap_sha256")

    hold = certify(0, [0., 0.])
    if not hold[2]["admitted"]:
        return covered_prefix_brake(vehicle, output, pivot["recovery_origin"], "B_LIVE_ROOT_HOLD_REFUSED")
    kept = hold
    reason, technical, native_detail = "B_NATIVE_COMMON_HORIZON", None, None
    with (output / "NATIVE_DECISIONS.jsonl").open("x", buffering=1) as details, (
        output / "FEEDBACK_SPANS.jsonl"
    ).open("x", buffering=1) as spans:
        def issue(end, command, reserve):
            begin = vehicle.count
            origin, length, _ = reserve
            assert origin <= begin < end <= origin + length + STOP
            spans.write(json.dumps({"start": begin, "end": end, "kind": "feedback",
                                    "origin": origin, "pulse": length}) + "\n")
            while vehicle.count < end:
                if vehicle.count % 5 == 0:
                    vehicle.scan()
                vehicle.step(*command, False)

        details.write(json.dumps({"type": "HOLD", "native": start, "certificate": hold[2]}) + "\n")
        try:
            while vehicle.count < end_feedback:
                tick = vehicle.count
                pos = vehicle.body()
                if math.dist(pos[:2], task["goal_xy"]) <= .34 and abs(
                    math.remainder(pos[2]-task["goal_yaw"], math.tau)
                ) <= .15:
                    reason = "B_NATIVE_POSE_STOP"
                    break
                packet = vehicle.scan()
                try:
                    gate.observe(packet)
                except (AssertionError, RuntimeError, ValueError) as error:
                    reason, technical = "B_TRACKER_UPDATE_FAILED", f"{type(error).__name__}: {error}"
                    break
                view = views.ControllerView(vehicle, packet, output)
                if original is not None:
                    if tick not in recorded:
                        assert terminal_row is not None and terminal_row["native"] == tick
                        reason, technical, native_detail = (terminal_row[key]
                                                           for key in ("reason", "technical", "native_detail"))
                        break
                    row = recorded[tick]
                    command, identity, costmap = (row[key] for key in ("command", "request_sha256", "costmap_sha256"))
                else:
                    try:
                        command, identity, costmap = native(view)
                    except RuntimeError as error:
                        reason = "B_NATIVE_SOLVER_REFUSED"
                        native_detail = str(error)
                        if not native_detail.startswith(method.upper() + "_REFUSED:"):
                            technical = native_detail
                        break
                assert signature(view) == identity and (costmap is None if method == "dwa" else len(costmap) == 64)
                speed, yaw = command
                if not (math.isfinite(speed) and math.isfinite(yaw) and 0. <= speed <= .1 and abs(yaw) <= speed/1.32+1e-12):
                    reason, native_detail = "B_NATIVE_COMMAND_DOMAIN_REFUSED", str(command)
                    break
                candidate = certify(5, command)
                accepted = candidate[2]["admitted"]
                if not accepted and not refresh_tried:
                    refresh_tried = True
                    retained = candidate[2]
                    states_before = (envelope_lo, envelope_hi, tube_start)
                    previous_pulses = dense.PULSES
                    dense.PULSES = (end_feedback - tick,)
                    try:
                        proof, _, lo, hi = dense.certificate(gate, base.current_origin(vehicle), packet["time"])
                    finally:
                        dense.PULSES = previous_pulses
                    available = bool(proof["dense_available"])
                    if available:
                        envelope_lo, envelope_hi, tube_start = lo, hi, tick
                        refreshed = certify(5, command)
                        accepted = refreshed[2]["admitted"]
                        if accepted:
                            candidate = refreshed
                    details.write(json.dumps({
                        "type": "REFRESH", "native": tick, "available": available,
                        "original": retained, "refreshed": refreshed[2] if available else None,
                        "admitted": accepted,
                    }) + "\n")
                    if not accepted:
                        envelope_lo, envelope_hi, tube_start = states_before
                details.write(json.dumps({"type": "APPLY" if accepted else "REFUSE", "native": tick,
                                          "command": command, "request_sha256": identity,
                                          "costmap_sha256": costmap, "certificate": candidate[2]}) + "\n")
                if not accepted:
                    reason = "B_NATIVE_COMMON_GATE_REFUSED"
                    break
                kept = candidate
                issue(tick + 5, command, kept)
        finally:
            if solver is not None:
                driver.close_solver(solver)
        stop = vehicle.count
        details.write(json.dumps({"type": "TERMINAL", "native": stop, "reason": reason,
                                  "technical": technical, "native_detail": native_detail}) + "\n")
        issue(stop + STOP, [0., 0.], kept)
    return stop, reason


def main():
    method, stage = sys.argv[1:]
    assert method in ARMS and stage == "capture"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    standard.Gate = Gate
    standard.execute = execute
    sys.argv[1:] = [SITE, method]
    standard.main()


if __name__ == "__main__":
    main()
