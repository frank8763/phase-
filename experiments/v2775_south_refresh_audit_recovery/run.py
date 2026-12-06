"""Audit the sealed south refresh and run the still-unused proposal screen."""
import hashlib
import importlib.util
import math
import os
import sys
from types import ModuleType, SimpleNamespace

import numpy as np

from dispatch import EXP, FAILED, OUT, ROOT, load


class AuditView:
    def __truediv__(self, name):
        directory = OUT / "drive" if name == "TRAJECTORY_AUDIT.json" else FAILED / "drive"
        return directory / name


def original_modules():
    south = EXP / FAILED.name
    dispatcher = sys.modules["dispatch"]
    old_run = sys.modules.get("run")
    try:
        sys.modules["dispatch"] = load(south / "dispatch.py", "phase_v2775_south_config")
        wrapper = load(south / "run.py", "phase_v2775_south_original")
        legacy = wrapper.original()
        scoped = ModuleType("dispatch")
        scoped.ANCHOR, scoped.PRIOR_SCREEN = legacy.ANCHOR, legacy.PRIOR_SCREEN
        scoped.EXP, scoped.load = EXP, load
        sys.modules["dispatch"] = scoped
        sys.modules["run"] = legacy
        audit = load(EXP / "v2761_north_positive_causal_refresh/audit.py", "phase_v2775_independent_causal")
    finally:
        sys.modules["dispatch"] = dispatcher
        if old_run is None:
            sys.modules.pop("run", None)
        else:
            sys.modules["run"] = old_run
    assert audit.comparison is legacy.comparison and audit.ANCHOR == legacy.ANCHOR
    assert audit.PRIOR_SCREEN is legacy.PRIOR_SCREEN
    return legacy, audit


def recover(base, manifest):
    original, audit = original_modules()
    saved = FAILED / "drive"
    output = OUT / "drive"
    output.mkdir()
    audit.write_audit(AuditView())
    checked = base.read(output / "TRAJECTORY_AUDIT.json")
    assert checked["passed"] and checked["matched_prefix_native"] == 6100 and checked["new_stationary_native"] == 2200
    assert checked["maximum_actor_coverage_gap_m"] <= 1e-7 and checked["minimum_physical_reserve_m"] >= 0

    planner = EXP / "v2281_strong_common_comparison/rpccr_planner.py"
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    sys.path.insert(1, str(planner.parent))
    assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
    pair = original.comparison()
    static, capture, worker, environment = pair.modules()
    import policy

    phase = base.read(original.ANCHOR / "RESULT.json")["phase"]
    assert phase == "south_opening_positive_offset_positive_axis_limit"
    task = pair.public_task(pair.ZERO / phase / "TASK.json")
    with np.load(saved / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        position = trace["qpos"][-1, :2]
        count = len(trace["time"])
        assert np.linalg.norm(trace["qvel"][-1, :2]) <= .003
    assert count == 8300
    endpoint = {"phase": phase, "physical_steps": count, "stop_native": 2200,
                "terminal_distance_m": math.dist(position, task["goal_xy"])}
    metadata = output / "RECONSTRUCTED_ENDPOINT.json"
    base.record.save(metadata, base.record.transport.encoded(endpoint))

    def read(path):
        return base.read(metadata if path == saved / "RESULT.json" else path)

    source = EXP / "v2758_pilot_positive_stopped_root_screen"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2775_native_screen_config")
        screen = load(source / "run.py", "phase_v2775_native_screen")
    finally:
        sys.modules["dispatch"] = previous
    screen.PILOT, screen.OUT = FAILED, OUT
    view = SimpleNamespace(read=read, record=base.record)
    result = screen.screen(view, pair, static, capture, worker, environment, policy, manifest, "")
    assert result["root_native"] == count and 0 < result["new_proposal_calls"] <= 15
    assert sys.modules["rpccr_planner"].__file__ == str(planner)
    base.record.save(output / "METHOD_SCREEN.json", base.record.transport.encoded(result))
    base.record.save(output / "RESULT.json", base.record.transport.encoded({
        "passed": True, "phase": phase, "root_native": count, "original_recorded_stationary_steps": 2200,
        "new_proposal_calls": result["new_proposal_calls"], "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
        "eligible": [name for name, row in result["methods"].items() if row["eligible"]],
        "technical_censors": [name for name, row in result["methods"].items() if row["candidate_classification"] == "technical_censor"],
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
            recover(base, manifest)
        except Exception as error:
            output = OUT / "drive"
            output.mkdir(exist_ok=True)
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
            }))
            raise


if __name__ == "__main__":
    main()
