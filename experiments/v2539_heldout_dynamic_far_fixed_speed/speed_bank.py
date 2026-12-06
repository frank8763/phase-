"""Reuse the moving reference with the fixed safety-certified speed bank."""
import json
from types import SimpleNamespace

import numpy as np

from dispatch import EXP,SCREEN,load

mover=load(EXP/"v2532_heldout_dynamic_live_reference/run.py","phase_v2532_original_reference")
certificate=mover.certificate
DEPARTURE,PREFIX,STOP,NORMAL,HOLD_TICKS=(mover.DEPARTURE,mover.PREFIX,mover.STOP,mover.NORMAL,mover.HOLD_TICKS)
advance,packet_at,outcome = mover.advance,mover.packet_at,mover.outcome
registered=json.loads((SCREEN/"drive/RESULT.json").read_bytes())["conditions"]["away_from_wall_at_start"]


def execute(vehicle, setup, task, driver, dense, fixed, geometry, path, audit=None, paired=None):
    # Only published geometry and current measurements enter the predictor.
    public = {key: setup[key] for key in ("known","limits","slew_per_second","actuator_ids","dt")}
    actor = dense.ref.GATES["RP-CCR-AXIS"](public)
    model = fixed.ProductionGate(public)
    from adaptive import TIMES

    shape = (len(TIMES),1,2)
    strip = {"lo":np.broadcast_to([-2.8,-5.],shape),"hi":np.broadcast_to([-2.1,5.],shape)}
    fallback = None
    status, fault = "MOVING_HORIZON", None
    paired_refusal_reproduced = False
    original_trial,*_ = registered["speed_comparison"]
    with path.open("x",buffering=1) as log:
        def emit(value):
            log.write(json.dumps(value,allow_nan=False)+"\n")

        for index,tick in enumerate(HOLD_TICKS):
            assert vehicle.count == tick
            proof, states = actor.try_pulse(dense.base.current_origin(vehicle),0,strip)
            assert proof["required_raw_m"] == certificate.FLOOR and len(states)==certificate.FORECAST+1
            emit({"tick":tick,"kind":"STATIONARY_HOLD","certificate":proof})
            if not proof["admitted"]:
                status = "STATIONARY_HOLD_REFUSED"
                break
            fallback = (tick, states[:,:3], strip, proof["minimum_raw_m"], "public_hold")
            if tick < DEPARTURE:
                following = HOLD_TICKS[index+1]
                if audit is not None:
                    audit(tick,following,fallback)
                advance(vehicle,following,(0.,0.))
        assert fallback is not None
        if status != "STATIONARY_HOLD_REFUSED":
            if paired is not None:
                paired(vehicle)
            follower = driver.Reference(task)
            last_scan = -1
            while True:
                tick = vehicle.count
                scan = packet_at(vehicle)
                distance, heading = outcome(vehicle, task)
                if distance <= task["pose_stop_radius_m"] and heading <= .15:
                    status = "POSE_STOP_TRIGGER"
                    break
                if tick >= DEPARTURE+NORMAL:
                    break
                try:
                    for packet in vehicle.sensor_rows[last_scan+1:]:
                        actor.observe({field:packet[field] for field in ("native_tick","time","ranges","xy","yaw")})
                    last_scan = len(vehicle.sensor_rows)-1
                    forecast = actor.bundle()
                    if forecast is None:
                        status = "NO_CAUSAL_TRACK"
                        break
                    proxy = SimpleNamespace(body=vehicle.body,scan=lambda:scan)
                    v,w,_ = follower.solve(proxy,task["goal_xy"])
                    command = (v,w)
                    live = fixed.live_origin(vehicle,scan["time"])
                    proof, _, _, poses, _ = certificate.evaluate(model,live,command,actor,geometry,forecast)
                    if tick == registered["native"]:
                        fields = {k: original_trial[k] for k in proof}
                        assert proof == fields and not proof["admitted"], "FAR_EXACT_REFUSAL_MISMATCH"
                        paired_refusal_reproduced = True
                    if paired_refusal_reproduced:
                        original = proof
                        nominal_speed,nominal_yaw = command
                        assert nominal_speed == .08
                        alternative = (.06,nominal_yaw*.06/nominal_speed)
                        trial,_,_,poses,_ = certificate.evaluate(model,live,alternative,actor,geometry,forecast)
                        if tick == registered["native"]:
                            archived=next(test for test in registered["speed_comparison"] if test["request"][0]==.06)
                            assert trial=={k:archived[k] for k in trial}
                        proof={**trial,"speed_bank_trials":[original,trial]}
                        command=alternative

                except (ValueError, AssertionError, RuntimeError) as error:
                    fault = f"{type(error).__name__}: {error}"
                    status = "CAUSAL_OR_PREDICTOR_ERROR"
                    break
                emit({"tick":tick,"kind":"ROUTE","certificate":proof})
                if not proof["admitted"]:
                    status = "ROUTE_CERTIFICATE_REFUSED"
                    break
                reserve = min(proof[k] for k in ("static_motion_m","static_stop_m","actor_motion_m","actor_stop_m"))
                fallback = (tick,poses,forecast,reserve,"route")
                if audit is not None:
                    audit(tick,tick+PREFIX,fallback)
                advance(vehicle,tick+PREFIX,command)

        start, _, _, _, kind = fallback
        normal = start + (PREFIX if kind=="route" else 0)
        stop_end = normal+STOP
        assert normal <= vehicle.count < stop_end
        if audit is not None:
            audit(vehicle.count,stop_end,fallback)
        emit({"tick":vehicle.count,"kind":"TERMINAL","status":status,"fault":fault,
              "retained_root":start,"normal_native":normal,"stop_end":stop_end})
        advance(vehicle,stop_end,(0.,0.))
        packet_at(vehicle)
    return normal,status,fault


mover.execute=execute
