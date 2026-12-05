"""Evaluate the unused later A roots and record only complete JSON."""
import hashlib
import json
import os

from dispatch import EXP, OUT, ROOT, load


TICKS = (4000, 4250)
ARMS = ("stationary", "active")


def encode(rows):
    for row in rows:
        row["track_y_contracted_frames"] = int(row["track_y_contracted_frames"])
    report = {"cases": rows, "new_physical_steps": 0, "new_formal_tasks": 0}
    return json.dumps(report, allow_nan=False, indent=2)+"\n"


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    hashes = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha for path, sha in hashes.items())
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    comparison = load(EXP / "v2437_a_causal_full_ray_history/screen.py")
    run = load(EXP / "v2390_dense_causal_prospective/run.py")
    ray = load(EXP / "v2424_exact_ray_observation_support/rays.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    audit = load(EXP / "v2414_a_observation_first_dense/screen.py")
    source = base.read(ROOT / "runs/v2427_a_late_measurement_comparison/drive/RESULT.json")
    rows = []
    with base.locks():
        for native_tick in TICKS:
            comparison.ROOT_TICK = native_tick
            rows.extend(comparison.test(run, ray, exact, audit, source, arm) for arm in ARMS)
    encoded = encode(rows)
    assert [(row["native_tick"], row["arm"]) for row in json.loads(encoded)["cases"]] == [
        (tick, arm) for tick in TICKS for arm in ARMS
    ]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        stream.write(encoded)


if __name__ == "__main__":
    main()
