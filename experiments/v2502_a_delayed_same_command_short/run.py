"""Run and audit the original forward control with five-step certification."""
import json
import os
import sys

from dispatch import ANCHOR, CASE, EXP, HERE, OUT, ROOT, load
from continuation import LATE, STOP, dense, base, ref
from continuation import execute as observed_prefix


cadence = 5
feedback_end = 7400
views = load(EXP / "v2469_dynamic_native_proposal_binding/run.py")
fixed_steering = load(EXP / "v2464_a_delayed_heading_matching/run.py").steered_rollout



def configure():
    dense.entry.OUT = OUT
    registered = ref.read(OUT / "REGISTERED_CERTIFICATES.json")
    screen = dense.online.branch.screen
    straight = screen.predict
    yaw = registered["late_yaw_rate_rad_s"]

    def prediction(setup, origin, pulse):
        if pulse == LATE:
            return fixed_steering(screen, setup, origin, pulse, yaw)
        return straight(setup, origin, pulse)

    screen.predict = prediction


def feedback(vehicle, gate, output, task, forecast, prelude, journal, scan, issue, audit):
    screen = dense.online.branch.screen
    start, _, _, envelope_lo, envelope_hi = forecast
    assert start == vehicle.count == 4000 and len(envelope_lo) == feedback_end - start + STOP + 1
    command = [dense.online.rules.SPEED, 0.]
    assert command == [.08, 0.]

    def certificate(steps, command, packet):
        tick = vehicle.count
        origin = base.current_origin(vehicle)
        states, controls, legal = views.rollout(screen, gate, origin, steps, *command)
        offset = tick - start
        assert abs(packet["time"] - .01 * tick) <= 1e-8
        lower, upper = (tube[offset:offset + len(states)] for tube in (envelope_lo, envelope_hi))
        assert len(lower) == len(upper) == len(states)
        static_m = float(screen.pose_values(gate.footprint, states[:, :3]).min() - .002)
        actor_m = float(screen.GEOMETRY.dynamic_lower(screen.motion_tracker, gate.footprint, states[:, :3],
                                                      lower, upper).min() - .002)
        proof = {"admitted": bool(legal and min(static_m, actor_m) >= screen.KERNEL.REQUIRED),
                 "static_m": static_m, "actor_m": actor_m, "stop_native": STOP, "pulse_native": steps,
                 "rollout_state_sha256": screen.digest(states), "rollout_ctrl_sha256": screen.digest(controls)}
        return tick, proof, states, lower, upper

    with (output / "FIXED_DECISIONS.jsonl").open("x", buffering=1) as details:
        def write(row):
            details.write(json.dumps(row, allow_nan=False) + "\n")

        idle = certificate(0, [0., 0.], scan())
        if not idle[1]["admitted"]:
            write({"type": "HOLD_REFUSAL", "native": start, "certificate": idle[1]})
            issue(prelude[0] + LATE + STOP, 0., prelude)
            return prelude[0] + LATE, "FIXED_ROOT_HOLD_REFUSAL"
        stored = idle
        write({"type": "HOLD", "native": start, "certificate": idle[1]})
        terminal = "FIXED_COMMON_FEEDBACK_HORIZON"
        while vehicle.count < feedback_end:
            tick = vehicle.count
            prediction = certificate(cadence, command, scan())
            admitted = prediction[1]["admitted"]
            write({"type": "APPLY" if admitted else "REFUSE", "native": tick, "command": command,
                   "certificate": prediction[1]})
            if not admitted:
                terminal = "FIXED_COMMON_GATE_REFUSED"
                break
            stored = prediction
            issue(tick + cadence, command[0], stored, command[1])
        stop = vehicle.count
        write({"type": "TERMINAL", "native": stop, "reason": terminal, "technical": None,
               "native_detail": None})
        journal.write(json.dumps({"action": "FEEDBACK_TERMINAL", "native": stop, "certificate": stored[1],
                                  "used": True, "tracking_fault": None}, allow_nan=False) + "\n")
        issue(stop + STOP, 0., stored)
        return stop, terminal


def execute(vehicle, gate, output, task, audit=None):
    return observed_prefix(vehicle, gate, output, task, OUT, feedback, audit)


def main():
    assert sys.argv[1:] == ["fixed", "capture"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    source = OUT / "SOURCE_READBACK.json"
    assert source.read_bytes() == (OUT / "ADMISSION_READBACK.json").read_bytes()
    for name, digest in ref.read(source)["files"].items():
        assert dense.online.branch.sha(ROOT / name) == digest, name
    configure()
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / CASE / "NAVIGATE/drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = ANCHOR
    base.Gate, base.execute = dense.Gate, execute
    base.main()


if __name__ == "__main__":
    main()
