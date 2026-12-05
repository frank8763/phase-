"""Compare fixed proposal lengths at the original held terminal measurement."""
import fcntl
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2312_crossing_macro_screen"
SCOPE = ROOT / "runs/v2307_causal_crossing/visible_crossing_B/REFERENCE/drive"
sys.path.insert(0, str(ROOT / "experiments/v2310_crossing_persistent_axis"))
from axis import Gate, PersistentGate
from policy import BASE, GEOMETRY, KERNEL, PRODUCTION, SCORER, envelope, motion_tracker, pose_values, predict, union_belief

PULSES = (0, 5, 25, 50, 100)


def main():
    assert os.sched_getaffinity(0) == {2}
    row = json.loads((SCOPE / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()[-1])
    assert row["native_tick"] == 1100 and row["selected"] == "TERMINAL_STOP"
    setup = json.loads((SCOPE / "vehicle/SETUP.json").read_text())
    samples = SCORER.load_scans(SCOPE / "vehicle/SENSORS.json.gz")
    observations = [sample for sample in samples if sample["native_tick"] <= 1100]
    gates = {"current_only": Gate(setup), "with_x_history": PersistentGate(setup)}
    assert len(observations) == 221
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for frame in observations:
            for gate in gates.values():
                gate.observe(frame)
        results = []

        def allocator(public_setup):
            return BASE.Metadata.make(PRODUCTION.Adapter, public_setup)

        for native in PULSES:
            current = {"forward_native": native, "zero_suffix_native": 2300-native, "modes": {}}
            for label, gate in gates.items():
                states, _, legal = predict(KERNEL, allocator, gate.setup, row["origin"], native)
                static = pose_values(gate.footprint, states[:, :3])
                lower, upper = envelope(union_belief, gate.estimate, True)
                dynamic = GEOMETRY.dynamic_lower(motion_tracker, gate.footprint, states[:, :3], lower, upper)
                bound = float(min(static.min(), dynamic.min()) - .002)
                current["modes"][label] = {"minimum_m": bound, "legal_full_stop": legal,
                                            "admitted": bool(legal and bound >= KERNEL.REQUIRED)}
            results.append(current)
        assert abs(results[0]["modes"]["current_only"]["minimum_m"]-row["hold"]["minimum_raw_m"]) <= 1e-10
        assert abs(results[-1]["modes"]["current_only"]["minimum_m"]-row["forward"]["minimum_raw_m"]) <= 1e-10
        proof = {"physical_steps": 0, "formal_task": False, "origin_native": 1100,
                 "required_m": KERNEL.REQUIRED, "results": results}
        with (OUT / "RESULT.json").open("x") as stream:
            json.dump(proof, stream, indent=2, allow_nan=False)
            stream.write("\n")
        print(proof)


if __name__ == "__main__":
    main()
