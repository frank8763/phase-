"""Recover the V2761 audit and screen using its sealed measured endpoint."""
import hashlib
import importlib.util
import math
import os
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, FAILED, OUT, ROOT, load


class AuditView:
    """Read the sealed input directory and route the new audit to this scope."""

    def __truediv__(self, name):
        directory = OUT / "drive" if name == "TRAJECTORY_AUDIT.json" else FAILED / "drive"
        return directory / name


def original_modules():
    source = EXP / FAILED.name
    dispatcher = sys.modules["dispatch"]
    prior_run = sys.modules.get("run")
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2764_original_config")
        refresh = load(source / "run.py", "phase_v2764_original_refresh")
        sys.modules["run"] = refresh
        audit = load(source / "audit.py", "phase_v2764_original_independent_audit")
    finally:
        sys.modules["dispatch"] = dispatcher
        if prior_run is None:
            sys.modules.pop("run", None)
        else:
            sys.modules["run"] = prior_run
    assert audit.comparison is refresh.comparison and audit.authority is refresh.authority
    return refresh, audit


def recover(base, manifest):
    recorded = FAILED / "drive"
    drive = OUT / "drive"
    drive.mkdir()
    refresh, audit = original_modules()
    assert not (recorded / "RESULT.json").exists()
    audit.write_audit(AuditView())
    verified = base.read(drive / "TRAJECTORY_AUDIT.json")
    assert verified["passed"] and verified["new_stationary_native"] == refresh.STOP
    pilot = base.read(refresh.ANCHOR / "RESULT.json")
    pair = refresh.comparison()
    static, capture, worker, environment = pair.modules()
    import policy

    driver = environment[0]
    planner = driver.OLD / "rpccr_planner.py"
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
    task = pair.public_task(pair.ZERO / pilot["phase"] / "TASK.json")
    with np.load(recorded / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        pose, velocity = trace["qpos"][-1], trace["qvel"][-1]
        count = len(trace["time"])
    assert count == refresh.START + refresh.STOP and np.linalg.norm(velocity[:2]) <= 0.003
    endpoint = {"phase": pilot["phase"], "physical_steps": count, "stop_native": refresh.STOP,
                "terminal_distance_m": math.dist(pose[:2], task["goal_xy"])}
    base.record.save(drive / "RECONSTRUCTED_ENDPOINT.json", base.record.transport.encoded(endpoint))

    def read(path):
        if path == recorded / "RESULT.json":
            return base.read(drive / "RECONSTRUCTED_ENDPOINT.json")
        return base.read(path)

    screen_source = EXP / refresh.PRIOR_SCREEN.name
    dispatcher = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(screen_source / "dispatch.py", "phase_v2764_original_screen_config")
        screen = load(screen_source / "run.py", "phase_v2764_original_screen")
    finally:
        sys.modules["dispatch"] = dispatcher
    screen.PILOT, screen.OUT = FAILED, OUT
    view = SimpleNamespace(read=read, record=base.record)
    result = screen.screen(view, pair, static, capture, worker, environment, policy, manifest, "")
    assert result["root_native"] == count and result["new_proposal_calls"] > 0
    assert sys.modules["rpccr_planner"].__file__ == str(planner)
    base.record.save(drive / "METHOD_SCREEN.json", base.record.transport.encoded(result))
    base.record.save(drive / "RESULT.json", base.record.transport.encoded({
        "passed": True, "root_native": count, "original_queue_exit": 1,
        "original_recorded_stationary_steps": refresh.STOP,
        "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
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
        for name, expected in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
        try:
            recover(base, manifest)
        except Exception as error:
            failure = OUT / "drive/FAILURE.json"
            failure.parent.mkdir(exist_ok=True)
            base.record.save(failure, base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
            }))
            raise


if __name__ == "__main__":
    main()
