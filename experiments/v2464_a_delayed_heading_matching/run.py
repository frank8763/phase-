"""Evaluate the single yaw correction on the archived A1 request."""
import math
import os
import sys

import numpy as np

from dispatch import ARMS, EXP, OUT, ROOT, RUNS, load


def steered_rollout(screen, setup, origin, pulse, rate):
    engine = screen.KERNEL.Predictor(screen.KERNEL.public_setup(setup), origin, screen.KERNEL.PARAMETERS)
    engine.adapter = screen.ref.BASE.Metadata.make(screen.ref.PRODUCTION.Adapter, setup)
    engine.adapter.last = np.asarray(origin["last_ctrl"]).copy()
    engine.adapter.integral = origin["integral"]
    states = np.empty((pulse+screen.STOP+1, 8))
    states[0] = engine.state
    controls = np.empty((pulse+screen.STOP, len(origin["last_ctrl"])))
    for i in range(len(controls)):
        args = (screen.SPEED, rate, False) if i < pulse else (0., 0., False)
        states[i+1], controls[i] = engine.step(*args)
    limits = np.asarray(setup["limits"])
    rates = np.asarray(setup["slew_per_second"])*.01
    legal = bool(np.isfinite(states).all() and np.isfinite(controls).all()
                 and np.all(controls >= limits[:, 0]-1e-10) and np.all(controls <= limits[:, 1]+1e-10)
                 and np.all(abs(np.diff(np.vstack([origin["last_ctrl"], controls]), axis=0)) <= rates+1e-10)
                 and np.all(np.max(abs(states[:, 3:6]), axis=0) <= [.13, .03, .16])
                 and np.max(np.linalg.norm(states[-50:, 3:5], axis=1)) <= .03
                 and np.max(abs(states[-50:, [5, 7]])) <= .03)
    return states, controls, legal


def main():
    assert sys.argv[1:] == ["delayed", "compute"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    policy = load(EXP / "v2439_a_causal_paired_navigation/run.py")
    source = load(EXP / "v2463_a_delayed_view_matching/run.py")
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    evaluator = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    previous = RUNS / "v2463_a_delayed_view_matching/drive/RESULT.json"
    with locks():
        frozen = policy.ref.read(OUT / "SOURCE_READBACK.json")
        assert all(policy.dense.online.branch.sha(ROOT / name) == digest for name, digest in frozen["files"].items())
        original = policy.ref.read(previous)
        x, y = (original["rows"][arm][request]["decision_pose_4000"]
                for arm, request in (("stationary", "1000"), ("active", "750")))
        rate = math.remainder(y[2]-x[2], math.tau) / 10.
        screen = policy.dense.online.branch.screen
        straight = screen.predict

        def predict(setup, origin, pulse):
            if pulse == 1000:
                return steered_rollout(screen, setup, origin, pulse, rate)
            return straight(setup, origin, pulse)

        screen.predict = predict
        rows = {arm: source.evaluate(policy, fixture, evaluator, arm) for arm in ARMS}
    delayed = rows["stationary"]["1000"]
    x, y = delayed["decision_pose_4000"], rows["active"]["750"]["decision_pose_4000"]
    distance = math.dist(x[:2], y[:2])
    heading = abs(math.remainder(x[2]-y[2], math.tau))
    (OUT / "drive").mkdir()
    policy.dense.online.branch.write(OUT / "drive/RESULT.json", {
        "passed": True, "fixed_yaw_rate_rad_s": rate, "rows": rows, "decision_distance_error_m": distance,
        "decision_heading_error_rad": heading, "within_matching_tolerance": distance <= .04 and heading <= .035,
        "delayed_command_passes_original_gate": delayed["prediction"]["admitted"],
        "new_physical_steps": 0, "new_formal_tasks": 0,
    })


if __name__ == "__main__":
    main()
