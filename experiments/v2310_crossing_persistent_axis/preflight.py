"""Replay saved causal inputs through both observation contracts at the held stop."""
import fcntl
import json
import os

import numpy as np

from axis import Gate, PersistentGate, KERNEL, ROOT, SCORER, TIMES, envelope, union_belief

OUT = ROOT / "runs/v2310_crossing_persistent_axis"
SCOPE = ROOT / "runs/v2307_causal_crossing/visible_crossing_B/REFERENCE/drive"


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {2}
    closure = ROOT / "runs/phase-v2307-causal-crossing-b-20261205-transport/REMOTE_CLOSURE.json"
    assert read(closure)["verified_members"] == 51
    result = read(SCOPE / "RESULT.json")
    assert result["termination"] == "NO_FRESH_CERTIFICATE" and result["normal_native"] == 1100
    log = [json.loads(line) for line in (SCOPE / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    initial, end = log[0], log[-1]
    setup = read(SCOPE / "vehicle/SETUP.json")
    scans = SCORER.load_scans(SCOPE / "vehicle/SENSORS.json.gz")
    checks = {}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        base, candidate = Gate(setup), PersistentGate(setup)
        actor = setup["actor"]
        assert actor["axis_xy"] == [0, 1]
        bad_x = 0
        for scan in scans:
            tick = scan["native_tick"]
            if tick > end["native_tick"]:
                break
            base.observe(scan)
            candidate.observe(scan)
            lower, upper = candidate.x_interval
            bad_x += int(not (lower-1e-7 <= actor["anchor_xy"][0] <= upper+1e-7))
            if tick not in (0, end["native_tick"]):
                continue
            original = initial if tick == 0 else end
            row = {"tick": tick, "x_interval_m": candidate.x_interval}
            for name in ("hold", "forward"):
                old, _ = base.certify(original["origin"], name == "forward")
                revised, _ = candidate.certify(original["origin"], name == "forward")
                assert abs(old["minimum_raw_m"] - original[name]["minimum_raw_m"]) <= 1e-10
                row[name] = {
                    "original_m": old["minimum_raw_m"], "revised_m": revised["minimum_raw_m"],
                    "admitted": revised["admitted"], "required_m": KERNEL.REQUIRED,
                }
            lo, hi = envelope(union_belief, candidate.estimate, True)
            phase = actor["omega_rad_s"]*(scan["time"]+TIMES) + actor["phase_rad"]
            truth = np.asarray(actor["anchor_xy"]) + (
                actor["amplitude_m"]*np.sin(phase))[:, None]*np.asarray(actor["axis_xy"])
            row["full_forecast_truth_excess_m"] = float(np.max(np.min(np.max(np.maximum(
                lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)))
            checks[str(tick)] = row
        admissible = bad_x == 0 and all(row["full_forecast_truth_excess_m"] <= 1e-7 for row in checks.values())
        admissible = admissible and all(row[key]["admitted"] for row in checks.values() for key in ("hold", "forward"))
        report = {"passed": admissible, "physical_steps": 0, "all_prior_x_coverage_failures": bad_x,
                  "saved_scans_through_terminal": end["native_tick"]//5+1, "checks": checks}
        with (OUT / "PREFLIGHT.json").open("x") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write("\n")
        print(report)


if __name__ == "__main__":
    main()
