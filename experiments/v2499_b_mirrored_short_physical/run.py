"""Exercise the fixed forward action with five-step recertification."""
import json

from dispatch import ARMS, CASE as KEY, EXP, HERE, OUT, REFERENCE, ROOT, SITE, load as load_path

implementation = load_path(EXP / "v2485_b_opposite_native_feedback/run.py")
online, ref, entry = implementation.online, implementation.ref, implementation.entry
scoped, Gate, STOP = implementation.scoped, implementation.Gate, implementation.STOP
execute = implementation.execute


def load(name, path):
    return load_path(path)


def feedback(vehicle, gate, output, task, method, lower, upper, pivot, register):
    dense, views, base = implementation.dense, implementation.views, implementation.base
    screen = dense.online.branch.screen
    command = [dense.online.rules.SPEED, 0.]
    start = vehicle.count
    end = start + pivot["pulse_native"]
    assert start == 3045 and end == 5645 and len(lower) == len(upper) == end - start + STOP + 1
    assert 0. < command[0] <= .1

    def certify(length, request):
        tick = vehicle.count
        origin = base.current_origin(vehicle)
        states, controls, legal = views.rollout(screen, gate, origin, length, *request)
        offset = tick - start
        lo, hi = (tube[offset:offset + len(states)] for tube in (lower, upper))
        assert len(lo) == len(hi) == len(states)
        static = float(screen.pose_values(gate.footprint, states[:, :3]).min() - .002)
        actor = float(screen.GEOMETRY.dynamic_lower(screen.motion_tracker, gate.footprint,
                                                   states[:, :3], lo, hi).min() - .002)
        accepted = bool(legal and min(static, actor) >= screen.KERNEL.REQUIRED)
        proof = {"admitted": accepted, "static_m": static, "actor_m": actor, "stop_native": STOP,
                 "pulse_native": length, "rollout_state_sha256": screen.digest(states),
                 "rollout_ctrl_sha256": screen.digest(controls)}
        if accepted and register is not None:
            register("feedback", length, states, min(static, actor), lo, hi)
        return tick, length, proof

    hold = certify(0, [0., 0.])
    if not hold[2]["admitted"]:
        return implementation.covered_prefix_brake(vehicle, output, pivot["recovery_origin"],
                                                    "B_LIVE_ROOT_HOLD_REFUSED")
    kept = hold
    reason = "B_NATIVE_COMMON_HORIZON"
    with (output / "NATIVE_DECISIONS.jsonl").open("x", buffering=1) as decisions, (
        output / "FEEDBACK_SPANS.jsonl"
    ).open("x", buffering=1) as spans:
        def issue(target, request, reserve):
            start_native = vehicle.count
            origin, length, _ = reserve
            assert origin <= start_native < target <= origin + length + STOP
            spans.write(json.dumps({"start": start_native, "end": target, "kind": "feedback",
                                    "origin": origin, "pulse": length}) + "\n")
            while vehicle.count < target:
                if vehicle.count % 5 == 0:
                    vehicle.scan()
                vehicle.step(*request, False)

        decisions.write(json.dumps({"type": "HOLD", "native": start, "certificate": hold[2]}) + "\n")
        while vehicle.count < end:
            tick = vehicle.count
            vehicle.scan()
            step = certify(5, command)
            accepted = step[2]["admitted"]
            decisions.write(json.dumps({"type": "APPLY" if accepted else "REFUSE", "native": tick,
                                        "command": command, "certificate": step[2]}) + "\n")
            if not accepted:
                reason = "B_NATIVE_COMMON_GATE_REFUSED"
                break
            kept = step
            issue(tick + 5, command, kept)
        brake = vehicle.count
        decisions.write(json.dumps({"type": "TERMINAL", "native": brake, "reason": reason,
                                    "technical": None, "native_detail": None}) + "\n")
        issue(brake + STOP, [0., 0.], kept)
    return brake, reason


implementation.feedback = feedback

if __name__ == "__main__":
    implementation.main()
