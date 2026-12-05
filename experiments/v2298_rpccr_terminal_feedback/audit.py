"""Compare predicted and recorded RPP-domain RP-CCR, then test a fresh-origin rescue."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"runs/v2298_rpccr_terminal_feedback"
PRIOR=ROOT/"runs/v2296_rpccr_pose_goal"
sys.path.insert(0,str(ROOT/"experiments/v2296_rpccr_pose_goal"))
import rpccr_pose

DRIVE=PRIOR/"open_turn/RP-CCR/drive"


def read(path):
    return json.loads(path.read_text())


def packet(row):
    time=row["steering"]["measured_at"]
    return dict(row,sim_time=time,body_measured_at=time,sent_at=time,dynamic_discovered=False)


def main():
    assert os.sched_getaffinity(0)=={4}
    initial=read(DRIVE/"vehicle/SETUP.json")
    profile=read(DRIVE/"profile/RPCCR_LIVE_PROFILE_PROOF.json")["actions"]
    task=read(PRIOR/"TASKS.json")["tasks"]["open_turn"]
    result=read(DRIVE/"RESULT.json")
    measured_file=DRIVE/"profile/RPCCR_LIVE_INPUTS.json"
    poses=read(measured_file)
    native=result["normal_native"]
    assert poses[0]["native_tick"]==0 and poses[-1]["native_tick"]==native
    pred,_ctrl,requests,_mem=rpccr_pose.predict(initial,packet(poses[0]),profile,tail=False)
    assert len(pred)==native+1
    with np.load(DRIVE/"vehicle/NATIVE_TRACE.npz",allow_pickle=False) as trace:
        q=trace["qpos"][:native]
        actual_yaw=np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
        xy_error=np.linalg.norm(q[:,:2]-pred[1:,:2],axis=1)
        yaw_error=np.abs(np.angle(np.exp(1j*(actual_yaw-pred[1:,2]))))
        physical_stop_speed=float(np.linalg.norm(trace["qvel"][native-1,:2]))
    applied=read(DRIVE/"vehicle/BODY_COMMANDS.json")
    applied_twist=np.asarray([r[1:3] for r in applied[:native]])
    assert np.max(np.abs(applied_twist-requests[:,:2]))<=1e-12
    assert physical_stop_speed<=.005

    rc=rpccr_pose.construct(initial,packet(poses[-1]),None,task["goal_xy"],
                             wall_s=60,max_expansions=300000,goal_yaw=task["goal_yaw"])
    output=rc.get("planned_body_requests",[])
    command_valid=bool(output) and all(0<=v<=.1 and abs(w)<=v/1.32+1e-12 for v,w,_ in output)
    stage_proof={"physical_steps":0,"predicted_terminal_heading_error_rad":
                 abs(math.remainder(float(pred[-1,2])-task["goal_yaw"],math.tau)),
                 "measured_terminal_heading_error_rad":
                 abs(math.remainder(float(actual_yaw[-1])-task["goal_yaw"],math.tau)),
                 "final_position_prediction_error_m":float(xy_error[-1]),
                 "final_yaw_prediction_error_rad":float(yaw_error[-1]),
                 "max_position_prediction_error_m":float(xy_error.max()),
                 "max_yaw_prediction_error_rad":float(yaw_error.max()),
                 "command_max_abs_delta":float(np.max(np.abs(applied_twist-requests[:,:2]))),
                 "saved_replan_origin_tick":native,"saved_replan_speed_m_s":physical_stop_speed,
                 "replan_status":rc["status"],"replan_action_targets":rc.get("actions"),
                 "replan_checks":rc.get("checks",{}),
                 "replan_predicted_yaw_error_rad":rc.get("predicted_terminal_yaw_error_rad"),
                 "replan_predicted_minimum_clearance_m":rc.get("minimum_raw_m"),
                 "replan_upper_terminal_distance_m":rc.get("terminal_goal_upper_m"),
                 "replan_eligible":bool(rc["passed"] and rc["functional_goal_source"] and command_valid),
                 "saved_input_sha256":hashlib.sha256(measured_file.read_bytes()).hexdigest()}
    with (OUT/"RESCUE_AUDIT.json").open("x") as f:
        json.dump(stage_proof,f,indent=2,allow_nan=False)
    print(json.dumps(stage_proof))


if __name__=="__main__":
    main()
