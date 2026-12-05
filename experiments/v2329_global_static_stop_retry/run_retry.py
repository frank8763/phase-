"""From a measured reserve stop, try one bounded forward renewal."""
import argparse
import fcntl
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2329_global_static_stop_retry"
PARENT = ROOT / "runs/v2328_global_static_entry_clearance"
KEY = "west_east_full"
METHOD = "RP-CCR-RECOVER"
spec = importlib.util.spec_from_file_location("offset_entry", ROOT / "experiments/v2328_global_static_entry_clearance/run_offset.py")
offset = importlib.util.module_from_spec(spec)
spec.loader.exec_module(offset)
bank, fixed, entry, guard = offset.bank, offset.fixed, offset.entry, offset.guard
paired, drive = entry.paired, entry.drive


def select(gate, packet, v, w, crawl):
    variants = bank.options(v, w)
    if crawl and v > .015:
        variants += ((.015, w*.015/v), (.015, 0.))
    rows = []
    for option in dict.fromkeys(variants):
        if option[0] <= .005:
            continue
        receipt = gate.prove(packet, *option)
        rows.append(receipt)
        if receipt["accepted"]:
            break
    return rows


class RetrySolver(bank.BankSolver):
    def __init__(self, nominal, vehicle, output):
        super().__init__(nominal, vehicle, output)
        self.started = None
        self.used = False

    def solve(self, vehicle, goal):
        v, w, nominal = self.nominal.solve(vehicle, goal)
        packet = fixed.live_origin(vehicle, float(vehicle.d.time))
        state = "normal"
        if self.started is None or np.linalg.norm(vehicle.d.qvel[:2]) <= .003:
            checks = select(self.gate, packet, v, w, self.started is not None)
        else:
            checks = []
        if checks and checks[-1]["accepted"] and checks[-1]["request"][0] > 0:
            if self.started is not None:
                self.used = True
                self.started = None
                state = "resumed"
        elif not self.used and (self.started is None or vehicle.count - self.started < 300):
            if self.started is None:
                self.started = vehicle.count
            checks.append(self.gate.prove(packet, 0., 0.))
            state = "hold"
        if not checks:
            raise RuntimeError("STATIC_RETRY_WAIT_BOUND")
        accepted = checks[-1]["accepted"]
        with self.output.open("a") as stream:
            stream.write(json.dumps({"origin": packet, "checks": checks, "accepted": accepted,
                                    "recovery_state": state}, allow_nan=False) + "\n")
        if not accepted:
            raise RuntimeError("STATIC_RETRY_BRAKE_OR_FORWARD_REFUSED")
        return *checks[-1]["request"], nominal


def preflight(task):
    scope = PARENT / KEY / "RP-CCR-GUIDED/drive"
    result = fixed.read(scope / "RESULT.json")
    packet = json.loads((scope / "COMMON_GUARD.jsonl").read_text().splitlines()[-1])["origin"]
    setup = fixed.read(scope / "vehicle/SETUP.json")
    _, parked, _ = fixed.measured_entry(scope / "vehicle", result["actual_native"], [0., 0.])
    gate = fixed.ProductionGate(setup)
    settle = gate.prove(packet, 0., 0.)
    mock = SimpleNamespace(body=lambda: parked["body"], scan=lambda: None)
    v, w, _ = drive.Reference(task).solve(mock, task["goal_xy"])
    retry = select(gate, parked, v, w, True)
    verdict = bool(settle["accepted"] and retry and retry[-1]["accepted"])
    data = {"passed": verdict, "physical_steps": 0, "actual_measured_stop": settle,
            "actual_stopped_pose_forward": retry}
    (OUT / "RECOVERY_QUALIFICATION.json").write_text(json.dumps(data, indent=2) + "\n")


def audit():
    entry.audit(METHOD)
    scope = OUT / KEY / METHOD / "drive"
    parent = PARENT / KEY / "RP-CCR-GUIDED/drive"
    length = fixed.read(parent / "RESULT.json")["normal_native"]
    with np.load(parent / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as b:
        maximum = max(float(np.max(np.abs(a[name][:length]-b[name][:length]), initial=0))
                      for name in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat"))
    rows = [json.loads(line) for line in (scope / "COMMON_GUARD.jsonl").read_text().splitlines()]
    hold = [row["origin"]["native_tick"] for row in rows if row["recovery_state"] == "hold"]
    resume = [row["origin"]["native_tick"] for row in rows if row["recovery_state"] == "resumed"]
    assert maximum <= 1e-8 and len(resume) <= 1 and len(hold) <= 60
    (scope / "TERMINAL_RETRY_AUDIT.json").write_text(json.dumps({
        "passed": True, "original_common_prefix": length, "prefix_max_error": maximum,
        "holds": hold, "resumptions": resume,
    }, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive", "audit"))
    args = parser.parse_args()
    fixed.OUT = entry.OUT = OUT
    guard.origin = fixed.live_origin
    entry.BrakeGate = guard.BrakeGate = fixed.ProductionGate
    task = fixed.read(OUT / "TASKS.json")["tasks"][KEY]
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "preflight":
            preflight(task)
            return
        source = fixed.read(OUT / "SOURCE_READBACK.json")
        for path, sha in source["files"].items():
            assert drive.pilot.sha(ROOT / path) == sha, path
        if args.stage == "audit":
            audit()
            return
        drive.OUT = paired.OUT = OUT
        paired.REFERENCE = PARENT
        proof = paired.read(PARENT / KEY / "PAIR_READBACK.json")
        for path, sha in proof["local_inputs"].items():
            assert drive.pilot.sha(ROOT / path) == sha, path
        drive.build_solver = lambda method, task, vehicle, output, source: RetrySolver(
            drive.Reference(task), vehicle, output)
        paired.run(task, METHOD, source)


if __name__ == "__main__":
    main()
