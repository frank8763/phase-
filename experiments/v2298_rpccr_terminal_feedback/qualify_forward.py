"""Regenerate the same captured stop with reverse actions removed at search time."""
import hashlib
import json
import os
from pathlib import Path

from audit import DRIVE, OUT, PRIOR, ROOT, packet, read

HERE=Path(__file__).resolve().parent
POSE=ROOT/"experiments/v2296_rpccr_pose_goal"


def main():
    assert os.sched_getaffinity(0)=={4}
    cpp=(POSE/"rpccr_search_v1.cpp").read_text()
    selector="for(int direction:{1,-1,0})"
    assert cpp.count(selector)==1
    target=HERE/"rpccr_search_v1.cpp"
    with target.open("x") as f:
        f.write(cpp.replace(selector,"for(int direction:{1,0})",1))
    source=(POSE/"rpccr_pose.py").read_text()
    assert source.count("runs/v2296_rpccr_pose_goal")==1
    planner=HERE/"rpccr_forward_pose.py"
    with planner.open("x") as f:
        f.write(source.replace("runs/v2296_rpccr_pose_goal","runs/v2298_rpccr_terminal_feedback",1))

    import rpccr_forward_pose

    setup=read(DRIVE/"vehicle/SETUP.json")
    observations=read(DRIVE/"profile/RPCCR_LIVE_INPUTS.json")
    task=read(PRIOR/"TASKS.json")["tasks"]["open_turn"]
    result=rpccr_forward_pose.construct(setup,packet(observations[-1]),None,task["goal_xy"],
                             wall_s=60,max_expansions=300000,goal_yaw=task["goal_yaw"])
    legal=bool(result.get("planned_body_requests")) and all(
        0<=v<=.1 and abs(w)<=v/1.32+1e-12 for v,w,_ in result["planned_body_requests"])
    binary,=(OUT/"analytical_cache").glob("*.so")
    data={"physics_steps":0,"terminal_origin_tick":observations[-1]["native_tick"],
          "terminal_origin_body":observations[-1]["body"],"status":result["status"],
          "full_pose_profile":bool(result.get("passed") and result.get("functional_goal_source") and legal),
          "checks":result.get("checks"),"actions":result.get("actions"),
          "predicted_heading_error_rad":result.get("predicted_terminal_yaw_error_rad"),
          "predicted_minimum_clearance_m":result.get("minimum_raw_m"),
          "expanded":result["expanded"],"predicted_upper_goal_distance_m":result.get("terminal_goal_upper_m"),
          "binary_path":str(binary.relative_to(ROOT)),
          "binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest()}
    with (OUT/"FORWARD_AUDIT.json").open("x") as f:
        json.dump(data,f,indent=2,allow_nan=False)
    print(json.dumps(data))


if __name__=="__main__":
    main()
