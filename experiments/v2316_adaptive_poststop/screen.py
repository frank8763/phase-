"""Look for fresh certificates during a previously executed full brake."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2316_adaptive_poststop"
RUN = ROOT / "runs/v2315_adaptive_crossing/visible_crossing_B/REFERENCE/drive"
CLOSURE = ROOT / "runs/phase-v2315-adaptive-causal-crossing-b-20261205-transport/REMOTE_CLOSURE.json"
sys.path.insert(0, str(ROOT / "experiments/v2315_adaptive_crossing"))
from adaptive import AdaptiveGate, BASE, PRODUCTION, SCORER, TIMES, choose, load
physical_origin = load(
    "v2315_saved_body_origin", ROOT / "experiments/v2315_adaptive_crossing/audit.py").physical_origin
from axis import Gate


class NoHistoryGate(AdaptiveGate):
    def observe(self, frame):
        Gate.observe(self, frame)


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert os.sched_getaffinity(0) == {2}
    assert read(CLOSURE)["verified_members"] > 0
    result = read(RUN / "RESULT.json")
    assert result["termination"] == "NO_FRESH_CERTIFICATE" and result["full_stop_complete"]
    assert read(RUN / "TRAJECTORY_AUDIT.json")["passed"]
    assert read(RUN / "REPLAY.json")["passed"]
    end = result["normal_native"]
    total = result["actual_native"]
    setup = read(RUN / "vehicle/SETUP.json")
    actor = setup["actor"]
    gates = {"current_frame_only": NoHistoryGate(setup), "fixed_x_history": AdaptiveGate(setup)}
    scans = SCORER.load_scans(RUN / "vehicle/SENSORS.json.gz")
    inputs = [CLOSURE, RUN / "RESULT.json", RUN / "REPLAY.json", RUN / "TRAJECTORY_AUDIT.json",
              RUN / "vehicle/NATIVE_TRACE.npz", RUN / "vehicle/SENSORS.json.gz", RUN / "vehicle/SETUP.json"]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        frames = []
        not_settled = []
        adapter = BASE.Metadata.make(PRODUCTION.Adapter, setup)
        with np.load(RUN / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            q, v, controls = trace["qpos"], trace["qvel"], trace["ctrl"]
            assert len(q) == total and total == end + 2200
            for scan in scans:
                k = scan["native_tick"]
                for gate in gates.values():
                    gate.observe(scan)
                offset = k-end
                if offset < 50 or offset % 25:
                    continue
                rest = v[k-50:k]
                speed_peak = float(np.linalg.norm(rest[:, :2], axis=1).max())
                yaw_rate_peak = float(abs(rest[:, 5]).max())
                if speed_peak > .03 or yaw_rate_peak > .03:
                    not_settled.append({"native_tick": k, "speed_peak_m_s": speed_peak,
                                        "yaw_rate_peak_rad_s": yaw_rate_peak})
                    continue
                adapter.last = controls[k-1, setup["actuator_ids"]].copy()
                adapter.integral = 0.
                origin = physical_origin(q[k-1], v[k-1], adapter)
                phase = actor["omega_rad_s"]*(scan["time"]+TIMES) + actor["phase_rad"]
                truth = np.asarray(actor["anchor_xy"]) + (
                    actor["amplitude_m"]*np.sin(phase))[:, None]*np.asarray(actor["axis_xy"])
                variants = {}
                for mode, gate in gates.items():
                    f = gate.bundle()
                    action, steps, forward, hold, _ = choose(gate, origin, f, 100, True)
                    lo, hi = f["lo"], f["hi"]
                    error = float(np.max(np.min(np.max(np.maximum(lo-truth[:, None],
                                                                    truth[:, None]-hi), axis=2), axis=1)))
                    variants[mode] = {"selected": action, "forward_native": steps if action == "FORWARD" else 0,
                                      "hold_minimum_m": hold["minimum_raw_m"],
                                      "hold_qualified": hold["admitted"],
                                      "forward_minimum_m": forward[-1]["minimum_raw_m"] if forward else None,
                                      "evaluator_center_excess_m": error,
                                      "causal_track_age_s": f["track_age_s"]}
                frames.append({"native_tick": k, "after_brake_started_native": offset,
                               "observed_time_s": scan["time"], "modes": variants})

        summary = {}
        for mode in gates:
            holds = [row for row in frames if row["modes"][mode]["hold_qualified"]]
            resumed = [row for row in frames if row["modes"][mode]["selected"] == "FORWARD"]
            violations = sum(row["modes"][mode]["evaluator_center_excess_m"] > 1e-7 for row in frames)
            summary[mode] = {"eligible_measurements": len(frames), "hold_certificates": len(holds),
                             "forward_certificates": len(resumed), "evaluated_coverage_violations": violations,
                             "first_new_hold": holds[0] if holds else None,
                             "first_new_forward": resumed[0] if resumed else None}
        with (OUT / "FRAMES.jsonl").open("x") as stream:
            for row in frames:
                stream.write(json.dumps(row, allow_nan=False) + "\n")
        evidence = {"physical_steps": 0, "formal_task": False, "terminal_origin_native": end,
                    "last_recorded_native": total, "summary": summary, "skipped_unsettled_frames": not_settled,
                    "source_sha256": {str(path.relative_to(ROOT)): sha(path) for path in inputs}}
        with (OUT / "RESULT.json").open("x") as stream:
            json.dump(evidence, stream, indent=2, allow_nan=False)
            stream.write("\n")
        print(summary)


if __name__ == "__main__":
    main()
