"""Run the unchanged vertical reference and candidates on the new public routes."""
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
OUT = ROOT / "runs/v2411_static_tracking_reserve_trial"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def diagnose(task):
    assert os.sched_getaffinity(0) == {2}
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
        paths = json.loads((OUT / task / "CERTIFICATE_INPUTS.json").read_text())
        for name, sha in (source | paths).items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        cert = load(EXP / "v2408_vertical_reference_certificate/screen.py")
        solver = load(EXP / "v2400_vertical_common_grid/run.py")
        solver.aligned.fixed.OUT = OUT
        actuator = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
        result = cert.screen(solver, load(EXP / "v2398_vertical_refusal_diagnostic/screen.py"), actuator, task, OUT)
        result["reference_gate_passed"] = (result["nominal_refusal_count"] == 0 and result["terminal_stop"]["accepted"])
        with (OUT / task / "CERTIFICATE/drive/RESULT.json").open("x") as f:
            json.dump(result, f, allow_nan=False, separators=(",", ":"))
            f.write("\n")


def main():
    label, operation = sys.argv[1:]
    task = label.replace("-", "_")
    assert task in {"north_south_full_pose", "south_north_full_pose"}
    if operation == "certificate":
        diagnose(task)
        return
    stage = load(EXP / "v2330_static_terminal_alignment/run_aligned.py")
    stage.OUT = OUT
    method, _, action = operation.rpartition("-")
    assert method in stage.METHODS and action in ("drive", "preflight", "audit")
    sys.argv[1:] = [action, task, method]
    stage.main()


if __name__ == "__main__":
    main()
