"""Compare five-step recertification to the archived identical forward command."""
import json
import os
import sys

import numpy as np

from dispatch import CASE, ENTRY, EXP, OUT, PREFIX_CODE, REGISTERED, ROOT, load


def main():
    assert sys.argv[1:] == ["fixed", "preflight"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    views = load(EXP / "v2469_dynamic_native_proposal_binding/run.py")
    prefix = load(PREFIX_CODE)
    stop = 2200
    command = [dense.online.rules.SPEED, 0.]
    assert 0. < command[0] <= .1
    screen = dense.online.branch.screen

    with locks():
        files = dense.ref.read(OUT / "SOURCE_READBACK.json")["files"]
        assert all(dense.online.branch.sha(ROOT / name) == sha for name, sha in files.items())
        task = dense.ref.read(REGISTERED / "CANDIDATE_TASKS.json")["tasks"][CASE]
        vehicle, packet, setup, gate, prediction, long = prefix.replay_prefix(
            dense, fixture, exact, task, OUT / "RECONSTRUCTION",
        )
        _, _, lo, hi = prediction
        start = vehicle.count
        end = start + long["pulse_native"]
        assert start == 3045 and end == 5645 and long["stop_native"] == stop
        assert len(lo) == len(hi) == end - start + stop + 1
        truth = exact.actor_at(setup["actor"], packet["time"] + .01 * np.arange(len(lo)))
        excess = np.min(np.max(np.maximum(lo - truth[:, None, :], truth[:, None, :] - hi), axis=2), axis=1)
        assert float(excess.max()) <= 1e-7
        root_origin = dense.base.current_origin(vehicle)
        holding = views.score(screen, gate, root_origin, task, 0, [0., 0.], lo, hi)
        nominal = views.score(screen, gate, root_origin, task, long["pulse_native"], command, lo, hi)
        for key in ("actor_m", "static_m", "rollout_state_sha256", "rollout_ctrl_sha256"):
            assert nominal[key] == long[key]
        short = None
        checks = 0
        output = OUT / "drive"
        output.mkdir()
        with (output / "MATCHED_PREFIX_SCORES.jsonl").open("x", buffering=1) as stream:
            while vehicle.count < end:
                tick = vehicle.count
                offset = tick - start
                vehicle.scan()
                origin = dense.base.current_origin(vehicle)
                result = views.score(screen, gate, origin, task, 5, command, lo[offset:], hi[offset:])
                checks += 1
                row = {"native": tick, "command": command, "score": result}
                stream.write(json.dumps(row) + "\n")
                if not result["common_safety_prediction_pass"]:
                    short = row
                    break
                for _ in range(5):
                    vehicle.step(*command, False)
        assert vehicle.maximum_ctrl_error == 0.
        saved = dense.ref.read(ENTRY / "drive/RESULT.json")
        assert saved["archived_long"] == long
        durations = tuple(item["pulse_native"] for item in long["lengths_considered"])
        assert durations == (1600, 2100, 2600)
        rows = {}
        with (output / "NATIVE_DURATION_SCORES.jsonl").open("x", buffering=1) as stream:
            for arm, candidate in saved["native_queries"].items():
                assert candidate["status"] == "in_domain"
                method_rows = []
                for duration in (5, *durations):
                    score = views.score(screen, gate, root_origin, task, duration, candidate["command"], lo, hi)
                    if duration == 5:
                        assert score == candidate["five_step_common_gate"]
                    row = {"method": arm, "command": candidate["command"], "score": score,
                           "joint_goal_safety_pass": score["common_safety_prediction_pass"]
                           and score["terminal_pose_prediction_pass"]}
                    stream.write(json.dumps(row) + "\n")
                    method_rows.append(row)
                rows[arm] = method_rows
        dense.online.branch.write(output / "RESULT.json", {
            "passed": True, "new_physical_steps": 0, "new_formal_tasks": 0,
            "common_hold": holding, "long_commitment": long, "first_short_refusal": short,
            "short_checks": checks, "actual_matching_prefix_native": vehicle.count,
            "matched_duration_native_proposals": rows,
            "eligible_native_long_durations": {
                arm: [row["score"]["action_native"] for row in results[1:] if row["joint_goal_safety_pass"]]
                for arm, results in rows.items()
            },
            "eligible_for_prospective_short": holding["common_safety_prediction_pass"] and vehicle.count > start,
            "maximum_actor_tube_excess_m": max(0., float(excess.max())),
            "maximum_reconstructed_ctrl_error": vehicle.maximum_ctrl_error,
        })


if __name__ == "__main__":
    main()
