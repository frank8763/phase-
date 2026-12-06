"""Follow the original schedule and consider two fixed causal checkpoints."""
import json

import numpy as np

from dispatch import CASE, EXP, load

prior = load(EXP / "v2439_a_causal_paired_navigation/run.py")
dense, base, ref = prior.dense, prior.base, prior.ref
STOP, EARLY, LATE, TRIGGER, INTERVAL = prior.STOP, prior.EARLY, prior.LATE, prior.TRIGGER, prior.INTERVAL
DECISION, FINISH = prior.DECISION, prior.FINISH
refined_forecast = prior.refined_forecast


def execute(vehicle, gate, output, task, arm_dir, feedback, audit=None):
    assert task["task_id"] == CASE and task["stop_native"] == STOP and DECISION+FINISH <= task["normal_native_cap"]
    first = EARLY if arm_dir.name == "active" else 0
    expected = ref.read(arm_dir / "REGISTERED_CERTIFICATES.json")
    history = []
    with (output / "ACTIVE_OBSERVATION.jsonl").open("x", buffering=1) as journal:
        fault = None

        def log(kind, tick, proof, used):
            row = {"action": kind, "native": tick, "certificate": proof, "used": used, "tracking_fault": fault}
            journal.write(json.dumps(row, allow_nan=False)+"\n")

        def scan():
            nonlocal fault
            rows = vehicle.sensor_rows
            packet = rows[-1] if rows and rows[-1]["native_tick"] == vehicle.count else vehicle.scan()
            if fault is None:
                try:
                    gate.observe(packet)
                    if vehicle.count <= DECISION and vehicle.count == len(history)*5:
                        prior = [-5., 5.]
                        if gate.estimate is not None:
                            cells = np.asarray(gate.estimate["outer_state_cells"])
                            prior = [float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())]
                        history.append(({key: packet[key] for key in ("xy", "yaw", "time", "ranges")}, prior))
                except (AssertionError, ValueError, RuntimeError) as error:
                    fault = f"{type(error).__name__}: {error}"
            return packet

        def certify(pulse, continuing=False):
            packet = scan()
            if fault is not None:
                return None
            online = dense.online
            online.branch.PULSE = pulse
            result = dense.base_certificate(gate, base.current_origin(vehicle), packet["time"])
            assert len(result[1]) == pulse+STOP+1 and result[0]["stop_native"] == STOP
            if continuing:
                assert len(history) == vehicle.count//5+1
                window = online.rules.SETTLED_WINDOW
                settled = bool(online.rules.settled([row["qvel"] for row in vehicle.rows[-window:]]))
                result = refined_forecast(gate, task, history, packet["time"], result, settled)
            return vehicle.count, *result

        def issue(end, command, reserve, yaw_rate=0.):
            stamp, proof, poses, lo, hi = reserve
            begin = vehicle.count
            assert stamp <= begin < end <= stamp+len(poses)-1
            if audit is not None:
                audit(begin, end, stamp, proof, poses, lo, hi)
            while vehicle.count < end:
                if vehicle.count % 5 == 0:
                    scan()
                vehicle.step(command, yaw_rate, False)

        speed = dense.online.rules.SPEED
        reserved = certify(first)
        assert reserved is not None and reserved[1]["admitted"] and reserved[1] == expected["initial"]
        log("INITIAL", 0, reserved[1], True)
        reserve_origin = first
        issue(INTERVAL, speed if first else 0., reserved)
        for tick in range(INTERVAL, TRIGGER+1, INTERVAL):
            assert vehicle.count == tick
            current = certify(0)
            accepted = current is not None and current[1]["admitted"]
            log("HOLD", tick, current[1] if current else None, accepted)
            if not accepted:
                issue(reserve_origin+STOP, 0., reserved)
                return reserve_origin, "OBSERVATION_RENEWAL_REFUSED"
            reserved, reserve_origin = current, tick
            if tick < TRIGGER:
                issue(tick+INTERVAL, 0., reserved)
        current = certify(LATE)
        accepted = current is not None and current[1]["admitted"]
        log("LATE", TRIGGER, current[1] if current else None, accepted)
        if not accepted:
            issue(TRIGGER+STOP, 0., reserved)
            return TRIGGER, "LATE_SENSING_REQUEST_NOT_ADMITTED"
        prefix = TRIGGER+LATE
        issue(prefix, speed, current)
        for checkpoint in (3750, DECISION):
            issue(checkpoint, 0., current)
            try:
                final = certify(FINISH, continuing=True)
            except Exception as error:
                fault = f"{type(error).__name__}: {error}"
                final = None
            accepted = final is not None and final[1]["admitted"]
            log("FINISH", checkpoint, final[1] if final else None, accepted)
            if accepted:
                if checkpoint != DECISION:
                    issue(prefix+STOP, 0., current)
                    return prefix, "FIXED_EARLY_ROOT_CHANGED"
                return feedback(vehicle, gate, output, task, final, current, journal, scan, issue, audit)
            if fault is not None:
                break
        issue(prefix+STOP, 0., current)
        return prefix, "FINAL_CAUSAL_REQUEST_REFUSED"
