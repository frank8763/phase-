"""Verify 18 independently archived public qualification results and their scope."""

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUT = RUNS / Path(__file__).resolve().parent.name
BASE = (
    (2860, "v2860_confirmation_g2_first_probe"),
    (2861, "v2861_confirmation_g2_d101_rpp"),
    (2863, "v2863_confirmation_g2_d101_dwa"),
    (2865, "v2865_confirmation_g2_mppi_physical_branch"),
    (2866, "v2866_confirmation_g2_d202_dwa"),
    (2871, "v2871_confirmation_g2_d202_mppi_saved_audit"),
    (2868, "v2868_confirmation_g2_d202_rpp"),
    (2869, "v2869_confirmation_g2_d202_rpccr"),
    (2872, "v2872_confirmation_g2_d101_dynamic_rpccr"),
)


def read(path):
    return json.loads(path.read_bytes())


def match_receipt(number, result):
    relative = str(result.relative_to(ROOT))
    digest = hashlib.sha256(result.read_bytes()).hexdigest()
    receipts = []
    for file in RUNS.glob(f"phase-v{number}-*-transport/REMOTE_CLOSURE.json"):
        data = read(file)
        if data["git_readback"]["files"].get(relative) == digest:
            assert data["verified_members"] > 0 and data["verified_blocks"] > 0
            receipts.append({"release_id": data["release_id"], "members": data["verified_members"],
                             "receipt": str(file.relative_to(ROOT))})
    if len(receipts) != 1:
        raise ValueError(f"Expected one independently verified release for {relative}: {len(receipts)}")
    return receipts[0]


def dynamic_pair():
    scopes = [RUNS / f"v{version}_confirmation_g2_d301_dynamic_{method}" / "drive"
              for version, method in ((2878, "axis"), (2879, "rpccr"))]
    a, b = [read(path / "DECISION.json") for path in scopes]
    assert a["forecast"] == "axis_cells" and b["forecast"] == "periodic_history"
    state = [(path / "DECISION_INPUT.json").read_bytes() for path in scopes]
    assert state[0] == state[1]
    assert {key: value for key, value in a["proposal"].items() if key != "elapsed_s"} == {
        key: value for key, value in b["proposal"].items() if key != "elapsed_s"
    }
    assert a["selected"]["commands"] == b["selected"]["commands"]
    motion = a["selected"]["motion_ticks"]
    assert motion == b["selected"]["motion_ticks"]
    return {
        "matched_prefix_and_request": True, "both_qualified": True, "motion_ticks": motion,
        "full_stop_ticks": 2200, "axis_actor_lower_m": a["selected"]["proof"]["actor_lower_m"],
        "full_actor_lower_m": b["selected"]["proof"]["actor_lower_m"],
    }


def main():
    assert os.sched_getaffinity(0) == {6}
    sequence = read(RUNS / "v2873_confirmation_g2_dynamic_methods/CHECKPOINT.json")
    assert sequence["status"] == "G2_PASSED" and sequence["capabilities_passed"] == 18
    continued = []
    for number in range(2874, 2883):
        run, = RUNS.glob(f"v{number}_confirmation_g2_*")
        continued.append((number, run.name))
    results = []
    for number, run in (*BASE, *continued):
        scope = RUNS / run
        result = scope / "drive/RESULT.json"
        observed = read(result)
        assert read(scope / "QUEUE_EXIT")["return_code"] == 0
        assert observed["formal_assignments"] == 0, run
        receipt = match_receipt(number, result)
        replay = observed.get("replay_steps", observed.get("replay_native"))
        actual = observed.get("vehicle_steps", observed.get("actual_native"))
        if number == 2865:
            actual = observed["prefix_replay_ticks"] + observed["new_motion_ticks"] + observed["stop_ticks"]
        floor = observed.get("minimum_actual_clearance_m", observed.get("minimum_clearance_m"))
        assert actual == replay and floor >= .15 and observed["maximum_exact_replay_error"] == 0., run
        results.append({"run": run, "method": observed["method"], "actual_native": actual,
                        "minimum_clearance_m": floor, **receipt})
    assert len(results) == 18
    OUT.mkdir(exist_ok=True)
    with (OUT / "RESULT.json").open("x") as stream:
        json.dump({"passed": True, "g2_count": 18, "runs": results, "D301_pair": dynamic_pair(),
                   "min_clearance_m": min(row["minimum_clearance_m"] for row in results),
                   "formal_assignments": 0, "new_vehicle_steps": 0, "new_native_queries": 0}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
