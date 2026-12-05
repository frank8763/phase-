"""Audit archived renewal receipts from their recorded location."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2325_global_static_common_guard"
scope = ROOT / "runs/v2324_global_static_renewal/west_east_full/RP-CCR-RENEWAL/drive"
baseline = ROOT / "runs/v2323_global_static_pair/west_east_full/RP-CCR/drive"
spec = importlib.util.spec_from_file_location(
    "phase_v2324_frozen_script", ROOT / "experiments/v2324_global_static_renewal/run_renewal.py")
frozen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frozen)


def read(path):
    return json.loads(path.read_text())


def main():
    assert os.sched_getaffinity(0) == {2}
    result = read(scope / "RESULT.json")
    assert read(scope / "INDEPENDENT_AUDIT.json")["passed"] and read(scope / "REPLAY.json")["passed"]
    n = read(baseline / "RESULT.json")["normal_native"]
    setup = read(scope / "vehicle/SETUP.json")
    incoming = {row["native_tick"]: row for row in read(scope / "profile/RPCCR_LIVE_INPUTS.json")}
    rows = [json.loads(line) for line in (scope / "RENEWAL_WITNESSES.jsonl").read_text().splitlines()]
    assert 0 < len(rows) <= 5 and all(row["accepted"] for row in rows[:-1])
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as observed, np.load(
            baseline / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
        ) as prior:
            prefix = max(float(np.max(np.abs(observed[name][:n] - prior[name][:n]), initial=0))
                         for name in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat"))
            checked = []
            for receipt in rows:
                tick = receipt["origin_native"]
                packet = incoming[tick]
                assert packet["body"] == receipt["origin_body"]
                if tick:
                    assert np.array_equal(packet["body"][:2], observed["qpos"][tick - 1, :2])
                    assert np.array_equal(packet["steering"]["position"], observed["qpos"][tick - 1, [7, 9]])
                    assert np.linalg.norm(observed["qvel"][tick - 1, :2]) <= .03
                origin = dict(packet, sim_time=tick*.01, body_measured_at=tick*.01,
                              sent_at=tick*.01, dynamic_discovered=False)
                public = frozen.rpccr_pose.public_setup(setup)
                states, _, _, _ = frozen.rpccr_pose.predict(public, origin, receipt["profile"], tail=False)
                legal, lower = frozen.predict_stop(setup, origin, {"actions": receipt["profile"], "state_path": states})
                assert legal == receipt["forward_domain"] and lower == receipt["stop_2200_lower_m"]
                assert receipt["accepted"] == (legal and lower >= frozen.rpccr_pose.REQUIRED)
                checked.append({"native_tick": tick, "forward_domain": legal, "stop_2200_lower_m": lower,
                                "reverse_requested_native": sum(action["ticks"] for action in receipt["profile"]
                                                                if action["gear"] < 0)})
    assert result["normal_native"] == n and prefix == 0. and len(checked) == 2
    data = {"passed": True, "independent_process": True, "prefix_native": n, "prefix_max_error": prefix,
            "checked": checked, "new_physical_steps": 0}
    (OUT / "V2324_RENEWAL_AUDIT_RECOVERED.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
