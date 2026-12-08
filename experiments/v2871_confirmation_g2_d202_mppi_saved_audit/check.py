"""Independently close the D202 MPPI causal audit on the original tape."""

import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
PRIOR = RUNS / "v2867_confirmation_g2_d202_mppi"
DWA = RUNS / "v2866_confirmation_g2_d202_dwa"
OUT = RUNS / HERE.name

sys.path.insert(0, str(ROOT))
from experiments.v2861_confirmation_g2_d101_rpp import audit as prefix
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M, STOP_TICKS
from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import ENGINE_BYTES, seed_row


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            result.update(block)
    return result.hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    assert os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    source = read(OUT / "SOURCE_READBACK.json")
    for name, sha in source["files"].items():
        assert digest(ROOT / name) == sha, name
    assert read(PRIOR / "QUEUE_EXIT")["return_code"] == 1
    assert "AttributeError: 'str' object has no attribute 'name'" in (PRIOR / "SERVICE.console").read_text()
    previous = PRIOR / "drive"
    assert read(previous / "FAILURE.json")["type"] == "CalledProcessError"
    assert not (previous / "RESULT.json").exists()
    physical, replay = (read(previous / name) for name in ("INDEPENDENT_AUDIT.json", "REPLAY.json"))
    assert physical["passed"] and physical["independent_process"] and not physical["formal_task"]
    assert physical["actual_native"] == physical["replay_native"] == 6500
    assert physical["bad_contacts"] == 0 and physical["minimum_clearance_m"] >= .15
    assert replay["passed"] and replay["replay_native"] == 6500
    assert replay["contact_mismatched_ticks"] == replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0
    decision = read(previous / "DECISION.json")
    proposal, selected = decision["proposal"], decision["selected"]
    assert proposal["seed"] == {**seed_row("D202"), "engine_bytes": ENGINE_BYTES,
                                "seeded_before_constructor": True}
    assert proposal["coherent_interposition"] and proposal["readonly_runs"]
    assert proposal["solver_calls"] == physical["solver_calls"] == 1
    assert decision["disposition"] == "candidate"
    assert selected["decision_tick"] == STOP_TICKS and selected["motion_ticks"] == 2100
    assert selected["end_tick"] == physical["actual_native"]
    proof = selected["proof"]
    assert proof["admitted"] and proof["stopped"] and proof["gear_sign_valid"] and proof["legal"]
    assert proof["predicted_steps"] == 2100 + STOP_TICKS and proof["static_lower_m"] >= PREDICTION_FLOOR_M
    tape = read(previous / "vehicle/BODY_COMMANDS.json")
    assert [row[1:3] for row in tape[STOP_TICKS:-STOP_TICKS]] == selected["commands"]

    view = OUT / "drive"
    view.mkdir()
    for name in ("vehicle", "PREFIX_PROOF.json", "DECISION_INPUT.json"):
        (view / name).symlink_to(previous / name)
    prefix.PRIOR = DWA / "drive"
    causal = ROOT / "experiments/v2866_confirmation_g2_d202_dwa/audit.py"
    sys.argv[1:] = [str(view)]
    prefix.runpy = type("Causal", (), {"run_path": staticmethod(lambda _path, *, run_name:
        runpy.run_path(str(causal), run_name=run_name))})
    try:
        prefix.main(view)
    finally:
        for name in ("vehicle", "PREFIX_PROOF.json", "DECISION_INPUT.json"):
            (view / name).unlink()
    observed = read(view / "CAUSAL_PACKET_AUDIT.json")
    assert observed["passed"] and observed["packets"] == physical["live_sensor_packets"] == 1301
    assert read(view / "COMMON_PREFIX_AUDIT.json")["matching_steps"] == STOP_TICKS
    write(view / "RESULT.json", {
        "status": "ACTUAL_G2_ENTRY_CHECK_PASSED", "closure": "SUPPLEMENTAL_SAVED_TAPE_AUDIT",
        "original_queue_exit": 1, "original_run": PRIOR.name, "method": physical["method"],
        "actual_native": 6500, "motion_ticks": 2100, "stop_ticks": STOP_TICKS, "replay_native": 6500,
        "minimum_clearance_m": physical["minimum_clearance_m"], "bad_contacts": 0,
        "maximum_exact_replay_error": 0., "causal_packets": observed["packets"],
        "original_solver_calls": 1, "new_solver_calls": 0, "new_vehicle_steps": 0,
        "new_physical_replay_steps": 0, "formal_assignments": 0,
    })


if __name__ == "__main__":
    import fcntl
    from contextlib import ExitStack

    with ExitStack() as stack:
        for name in ("v1643_formal_parent_metadata/OWNER.lock", "v648_static_unknown/execution.lock"):
            stream = stack.enter_context((RUNS / name).open("rb"))
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        main()
