"""Execute a registered short displacement and collect causal measurements at rest."""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2421_a_active_view_capture"
REFERENCE = RUNS / "v2356_crossing_a_visible_reference"
CASE = "visible_crossing_A"
STOP, PULSE, CHECK_INTERVAL, OBSERVE_THROUGH = 2200, 250, 250, 3000


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dense = load(EXP / "v2390_dense_causal_prospective/run.py")
base, ref = dense.base, dense.ref
dense.entry.OUT = OUT


def execute(vehicle, gate, output, task, audit=None):
    initial = ref.read(OUT / "INITIAL_CERTIFICATE.json")
    assert task["task_id"] == CASE and task["stop_native"] == STOP
    with (output / "ACTIVE_OBSERVATION.jsonl").open("x", buffering=1) as log:
        tracking_fault = None

        def scan():
            nonlocal tracking_fault
            rows = vehicle.sensor_rows
            packet = rows[-1] if rows and rows[-1]["native_tick"] == vehicle.count else vehicle.scan()
            if tracking_fault is None:
                try:
                    gate.observe(packet)
                except (ValueError, AssertionError, RuntimeError) as error:
                    tracking_fault = f"{type(error).__name__}: {error}"
            return packet

        def issue(until, command, reserve):
            root, proof, poses, lower, upper = reserve
            begin = vehicle.count
            assert root <= begin <= until <= root+len(poses)-1
            if audit is not None:
                audit(begin, until, root, proof, poses, lower, upper)
            while vehicle.count < until:
                if vehicle.count % 5 == 0:
                    scan()
                vehicle.step(command, 0., False)

        def certify(pulse):
            packet = scan()
            if tracking_fault is not None:
                return None
            dense.online.branch.PULSE = pulse
            proof, poses, low, high = dense.base_certificate(gate, base.current_origin(vehicle), packet["time"])
            assert len(poses) == pulse+STOP+1 and proof["stop_native"] == STOP
            return vehicle.count, proof, poses, low, high

        active = certify(PULSE)
        assert active is not None and active[1] == initial and initial["admitted"]
        log.write(json.dumps({"action":"PEEK","native":0,"certificate":initial},allow_nan=False)+"\n")
        issue(PULSE, dense.online.rules.SPEED, active)
        final_stop_root = PULSE
        normal_end = OBSERVE_THROUGH
        termination = "ACTIVE_OBSERVATION_COMPLETED"
        for tick in range(PULSE, OBSERVE_THROUGH+1, CHECK_INTERVAL):
            assert vehicle.count == tick
            current = certify(0)
            passed = current is not None and current[1]["admitted"]
            log.write(json.dumps({"action":"RENEW","native":tick,"admitted":passed,
                                  "certificate":current[1] if current else None,"tracking_fault":tracking_fault},
                                 allow_nan=False)+"\n")
            if not passed:
                normal_end = final_stop_root
                termination = "ACTIVE_OBSERVATION_RESERVE_EXHAUSTED"
                break
            active, final_stop_root = current, tick
            if tick < OBSERVE_THROUGH:
                issue(tick+CHECK_INTERVAL, 0., active)
        assert normal_end == final_stop_root
        issue(final_stop_root+STOP, 0., active)
    return normal_end, termination


def main():
    base.HERE = HERE
    base.OUT = OUT
    base.SCOPE = OUT / CASE / "PEEK/drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = REFERENCE
    base.Gate, base.execute = dense.Gate, execute
    base.main()


if __name__ == "__main__":
    main()
