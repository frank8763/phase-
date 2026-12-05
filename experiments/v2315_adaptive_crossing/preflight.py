"""Verify the selector at startup and the exact earlier rejection frame."""
import fcntl
import hashlib
import json
import os
import time

from adaptive import AdaptiveGate, ROOT, SCORER, PULSES, choose

OUT = ROOT / "runs/v2315_adaptive_crossing"
SCOPE = ROOT / "runs/v2307_causal_crossing/visible_crossing_B/REFERENCE/drive"


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {2}
    closure = ROOT / "runs/phase-v2307-causal-crossing-b-20261205-transport/REMOTE_CLOSURE.json"
    assert read(closure)["verified_members"] > 0
    for audit in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
        assert read(SCOPE / audit)["passed"]
    rows = [json.loads(line) for line in (SCOPE / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    assert rows[0]["native_tick"] == 0 and rows[-1]["native_tick"] == 1100
    paths = [closure, SCOPE / "CAUSAL_DECISIONS.jsonl", SCOPE / "vehicle/SETUP.json",
             SCOPE / "vehicle/SENSORS.json.gz", ROOT / "runs/v2312_crossing_macro_screen/RESULT.json"]
    setup = read(SCOPE / "vehicle/SETUP.json")
    offline = read(paths[-1])
    gate = AdaptiveGate(setup)
    checks = {}
    began = time.monotonic()
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for scan in SCORER.load_scans(SCOPE / "vehicle/SENSORS.json.gz"):
            index = scan["native_tick"]
            if index > 1100:
                break
            gate.observe(scan)
            if index not in (0, 1100):
                continue
            origin = rows[0 if index == 0 else -1]["origin"]
            forecast = gate.bundle()
            tick = time.monotonic()
            action, length, candidates, hold, _ = choose(gate, origin, forecast, 8500-index, index == 0)
            checks[str(index)] = {"selected": action, "positive_native": length, "forward": candidates,
                                  "hold": hold, "runtime_s": time.monotonic()-tick}
            assert action == "FORWARD" and length == (100 if index == 0 else 50)
            if index == 1100:
                result = {item["forward_native"]: item["modes"]["with_x_history"]
                          for item in offline["results"]}
                geometry = {native: gate.try_pulse(origin, native, forecast)[0] for native in (*PULSES, 0)}
                for native, trial in geometry.items():
                    assert abs(trial["minimum_raw_m"]-result[native]["minimum_m"]) <= 1e-10
                    assert trial["admitted"] == result[native]["admitted"]
                checks[str(index)]["all_fixed_candidates"] = geometry
                limited = choose(gate, origin, forecast, 25)
                assert limited[0:2] == ("FORWARD", 25)
                assert choose(gate, origin, None, 100, True)[0] == "REFUSE"
                assert choose(gate, origin, None, 100)[0] == "TERMINAL_STOP"
    artifact = {"passed": True, "physical_steps": 0, "checks": checks,
                "elapsed_s": time.monotonic()-began,
                "input_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in paths}}
    with (OUT / "PREFLIGHT.json").open("x") as stream:
        json.dump(artifact, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(artifact)


if __name__ == "__main__":
    main()
