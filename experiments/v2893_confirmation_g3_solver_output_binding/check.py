"""Verify G3's actual public RP-CCR worker at the sealed D101 RPP root."""

from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget

RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
ANCHOR = RUNS / "v2861_confirmation_g2_d101_rpp/drive"


def emit(path, data):
    with path.open("xb") as stream:
        stream.write(inputs.encode(data))


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert int(os.environ["PHASE_HOST_NET_INODE"]) != Path("/proc/self/ns/net").stat().st_ino
    source = inputs.read(OUT / "SOURCE_READBACK.json")["files"]
    for filename, digest in source.items():
        assert hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() == digest, filename
    assert inputs.read(ANCHOR / "RESULT.json")["passed"]
    saved = inputs.read(ANCHOR / "DECISION_INPUT.json")
    expected = inputs.read(ANCHOR / "DECISION.json")
    root = saved["origin"]
    drive = OUT / "drive"
    drive.mkdir()
    timer = DecisionBudget()
    command = [sys.executable, "-B", str(HERE / "worker.py")]

    def run(mode, **arguments):
        request = {"mode": mode, "public": saved["public"], "origin": root, "history": [saved["packet"]],
                   "method": "RPP", "dynamic": False, "wall_seconds": timer.remaining(), **arguments}
        return json.loads(timer.worker(command, data=inputs.encode(request)))

    (drive / "PUBLIC_SOLVER").mkdir()
    hold = run("hold", count=2200)
    emit(drive / "STANDALONE.json", hold)
    assert hold["proof"] == inputs.read(ANCHOR / "STANDALONE_BRAKE.json")
    candidate = run("candidate", route=saved["task"], remaining=24000, reply=None, source=source, out=str(OUT))
    emit(drive / "CANDIDATE.json", candidate)
    assert candidate["commands"] == expected["selected"]["commands"]
    assert candidate["proof"] == expected["selected"]["proof"]
    for key, value in expected["proposal"].items():
        if key != "elapsed_s":
            assert candidate["native_reply"][key] == value, key
    assert candidate["solver_calls"] == 1
    emit(drive / "RESULT.json", {"status": "ACTUAL_G2_ENTRY_CHECK_PASSED",
         "scope": "G3_D101_RPP_SAVED_OUTPUT_BINDING", "standalone_exact": True, "profile_exact": True,
         "native_queries": 1, "vehicle_steps": 0, "replay_steps": 0, "formal_assignments": 0})


if __name__ == "__main__":
    with ExitStack() as stack:
        for name in ("v1643_formal_parent_metadata/OWNER.lock", "v648_static_unknown/execution.lock"):
            lock = stack.enter_context((RUNS / name).open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            main()
        except Exception as error:
            drive = OUT / "drive"
            drive.mkdir(exist_ok=True)
            detail = getattr(error, "stderr", b"") or b""
            emit(drive / "FAILURE.json", {"type": type(error).__name__, "error": str(error),
                                          "stderr_tail": detail.decode(errors="replace")[-4000:],
                                          "formal_assignments": 0})
            raise
