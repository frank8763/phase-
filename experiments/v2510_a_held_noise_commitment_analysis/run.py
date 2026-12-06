"""Check the same-command short certificate along two measured A1 long trajectories."""
import json
import os
import sys

import numpy as np

from dispatch import CASE, EXP, OUT, PARENT, PREFIX_CODE, ROOT, ROOTS, load


def compare(policy, views, exact, fixture, task, directory, label, checkpoint, stream):
    views.ROOT_TICK = checkpoint
    vehicle, packet, setup, gate, history, expected = views.restore_root(policy, exact, fixture, directory)
    root = vehicle.count
    assert root == checkpoint and checkpoint in (3750, 4000) and vehicle.maximum_ctrl_error == 0.
    policy.dense.online.branch.PULSE = 3400
    origin = policy.base.current_origin(vehicle)
    original = policy.dense.base_certificate(gate, origin, packet["time"])
    window = policy.dense.online.rules.SETTLED_WINDOW
    settled = bool(policy.dense.online.rules.settled([row["qvel"] for row in vehicle.rows[-window:]]))
    long, states, lo, hi = policy.refined_forecast(gate, task, history, packet["time"], original, settled)
    assert long == expected and long["admitted"] and len(states) == 3400 + 2200 + 1
    truth = exact.actor_at(setup["actor"], packet["time"] + .01 * np.arange(len(states)))
    excess = np.min(np.max(np.maximum(lo - truth[:, None, :], truth[:, None, :] - hi), axis=2), axis=1)
    assert float(excess.max()) <= 1e-7
    screen = policy.dense.online.branch.screen
    command = [policy.dense.online.rules.SPEED, 0.]
    assert command == [.08, 0.]
    nominal = views.score(screen, gate, origin, task, 3400, command, lo, hi)
    for key in ("actor_m", "static_m", "rollout_state_sha256", "rollout_ctrl_sha256"):
        assert nominal[key] == long[key]
    hold = views.score(screen, gate, origin, task, 0, [0., 0.], lo, hi)
    refusal = None
    checks = 0
    while vehicle.count < root + 3400:
        tick = vehicle.count
        offset = tick - root
        vehicle.scan()
        score = views.score(screen, gate, policy.base.current_origin(vehicle), task, 5, command,
                            lo[offset:], hi[offset:])
        row = {"history": label, "native": tick, "command": command, "score": score}
        stream.write(json.dumps(row) + "\n")
        checks += 1
        if not score["common_safety_prediction_pass"]:
            refusal = row
            break
        for _ in range(5):
            vehicle.step(*command, False)
    assert vehicle.maximum_ctrl_error == 0.
    return {"original_long_certificate": long, "common_hold": hold, "first_short_refusal": refusal,
            "certified_short_checks": checks, "same_measured_command_prefix_native": vehicle.count,
            "eligible_for_live_short_comparison": bool(hold["common_safety_prediction_pass"] and refusal
                                                      and vehicle.count > root),
            "actor_coverage_excess_m": max(0., float(excess.max())),
            "maximum_reconstructed_control_error": vehicle.maximum_ctrl_error}


def main():
    assert sys.argv[1:] == ["fixed", "preflight"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    policy = load(EXP / "v2439_a_causal_paired_navigation/run.py")
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    views = load(PREFIX_CODE)
    output = OUT / "drive"
    with locks():
        files = policy.ref.read(OUT / "SOURCE_READBACK.json")["files"]
        assert all(policy.dense.online.branch.sha(ROOT / name) == sha for name, sha in files.items())
        task = policy.ref.read(PARENT / "TASKS.json")["tasks"][CASE]
        assert task["seed"] == 10060108 and task["stop_native"] == 2200
        observed = policy.ref.read(OUT / "OBSERVED.json")
        output.mkdir()
        with (output / "MATCHED_PREFIX_SCORES.jsonl").open("x", buffering=1) as stream:
            results = {label: compare(policy, views, exact, fixture, task, directory,
                                      label, observed[label]["used_finish_native"], stream)
                       for label, (directory, _) in ROOTS.items()
                       if observed[label]["used_finish_native"] is not None}
        policy.dense.online.branch.write(output / "RESULT.json", {
            "passed": True, "new_physical_steps": 0, "new_formal_tasks": 0,
            "histories": results, "source_physical_outcomes": observed,
        })


if __name__ == "__main__":
    main()
