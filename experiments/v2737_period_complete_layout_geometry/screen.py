"""Run the added integer delays with the archived full-footprint evaluator."""
import hashlib
import json
import math
import os

from dispatch import EXP, OUT, PRIOR, REGISTRATION, ROOT, load


def read(path):
    return json.loads(path.read_bytes())


def main():
    assert os.sched_getaffinity(0) == {4}
    for name, digest in read(OUT / "SOURCE_FREEZE.json")["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    original = read(REGISTRATION)
    first, original_last = original["departure_delay_seconds"]
    period = math.tau / original["actor"]["omega_rad_s"]
    extra_first, extra_last = original_last + 1, math.ceil(period) - 1
    assert (first, original_last, extra_first, extra_last) == (0, 40, 41, 96)
    config = {**original, "departure_delay_seconds": [extra_first, extra_last]}
    old = read(PRIOR / "drive/RESULT.json")["cases"]
    evidence = read(PRIOR / "REFERENCES.json")
    evaluate = load(EXP / "v2730_new_layout_actor_geometry/screen.py").evaluate
    clearance = load(EXP / "v2370_b_phase_reference_geometry/screen.py").clearance
    floor = original["forecast_floor_m"]
    cases = {}
    for case in original["cases"]:
        key = case["layout"]
        prior = old[key]
        if prior["status"] != "phase_witness_missing":
            cases[key] = {"status": "unexecuted", "original_status": prior["status"]}
            continue
        assert evidence[key]["classification"] == "strict_arrival"
        new = evaluate(case, config, ROOT / evidence[key]["vehicle"], clearance)
        for field in ("actor", "phases", "actor_sweep_static_lower_m", "actor_sweep_junction_lower_m",
                      "initial_actor_center_distance_m", "movement_padding_m"):
            assert new[field] == prior[field], field
        earliest = {phase: witness or new["earliest_individual_delays"][phase]
                    for phase, witness in prior["earliest_individual_delays"].items()}
        assert prior["earliest_common_delay_s"] is None and new["status"] != "sweep_refused"
        qualified = all(witness is not None and witness["lower_m"] >= floor for witness in earliest.values())
        cases[key] = {**new, "original_status": prior["status"], "supplement_status": new["status"],
                      "status": "geometry_admitted" if qualified else "phase_witness_missing",
                      "earliest_individual_delays": earliest,
                      "supplement_individual_delays": new["earliest_individual_delays"]}
    assert list(cases) == [row["layout"] for row in original["cases"]]
    result = {"cases": cases, "original_delay_seconds": [first, original_last],
              "supplement_delay_seconds": [extra_first, extra_last], "actor_period_seconds": period,
              "new_physical_steps": 0, "new_formal_assignments": 0}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
