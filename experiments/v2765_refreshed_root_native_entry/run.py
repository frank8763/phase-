"""Run the unexecuted native screen using the frozen V2758 path binding."""
import hashlib
import importlib.util
import math
import os
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, FAILED, OUT, RECOVERY, ROOT, load


def scoped(source, filename, binding):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", binding + "_config")
        return load(source / filename, binding)
    finally:
        sys.modules["dispatch"] = previous


def screen_root(base, manifest):
    output = OUT / "drive"
    output.mkdir()
    checked = base.read(RECOVERY / "drive/TRAJECTORY_AUDIT.json")
    assert checked["passed"] and checked["matched_prefix_native"] == 6100 and checked["new_stationary_native"] == 2200
    assert checked["maximum_actor_coverage_gap_m"] <= 1e-7 and checked["minimum_physical_reserve_m"] >= 0
    solver_dir = EXP / "v2281_strong_common_comparison"
    planner = solver_dir / "rpccr_planner.py"
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    sys.path.insert(1, str(solver_dir))
    spec = importlib.util.find_spec("rpccr_planner")
    assert spec is not None and spec.origin == str(planner)

    refresh = scoped(EXP / FAILED.name, "run.py", "phase_v2765_original_refresh")
    pair = refresh.comparison()
    static, capture, worker, environment = pair.modules()
    assert environment[0].OLD == solver_dir and importlib.util.find_spec("rpccr_planner").origin == str(planner)
    import policy

    recorded = FAILED / "drive"
    pilot = base.read(refresh.ANCHOR / "RESULT.json")
    task = pair.public_task(pair.ZERO / pilot["phase"] / "TASK.json")
    with np.load(recorded / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        final_xy = trace["qpos"][-1, :2]
        count = len(trace["time"])
        assert np.linalg.norm(trace["qvel"][-1, :2]) <= 0.003
    assert count == refresh.START + refresh.STOP
    endpoint = {"phase": pilot["phase"], "physical_steps": count, "stop_native": refresh.STOP,
                "terminal_distance_m": math.dist(final_xy, task["goal_xy"])}
    endpoint_path = output / "RECONSTRUCTED_ENDPOINT.json"
    base.record.save(endpoint_path, base.record.transport.encoded(endpoint))

    def read(path):
        return base.read(endpoint_path if path == recorded / "RESULT.json" else path)

    screen = scoped(EXP / refresh.PRIOR_SCREEN.name, "run.py", "phase_v2765_original_screen")
    screen.PILOT, screen.OUT = FAILED, OUT
    view = SimpleNamespace(read=read, record=base.record)
    result = screen.screen(view, pair, static, capture, worker, environment, policy, manifest, "")
    assert result["root_native"] == count and 0 < result["new_proposal_calls"] <= 15
    assert sys.modules["rpccr_planner"].__file__ == str(planner)
    base.record.save(output / "METHOD_SCREEN.json", base.record.transport.encoded(result))
    base.record.save(output / "RESULT.json", base.record.transport.encoded({
        "passed": True, "root_native": count, "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
        "new_proposal_calls": result["new_proposal_calls"],
        "eligible": [method for method, row in result["methods"].items() if row["eligible"]],
        "dispositions": {method: row["candidate_classification"] for method, row in result["methods"].items()},
    }))


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, digest in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        try:
            screen_root(base, manifest)
        except Exception as error:
            failure = OUT / "drive/FAILURE.json"
            failure.parent.mkdir(exist_ok=True)
            base.record.save(failure, base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
            }))
            raise


if __name__ == "__main__":
    main()
