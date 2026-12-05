"""Bind the existing RP-CCR search and independent reconstruction to goal yaw."""
import hashlib
import json
import math
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/"runs/v2296_rpccr_pose_goal"
PARENT=ROOT/"experiments/v2294_aligned_curvature"
EVIDENCE=ROOT/"runs/v2291_comparison_development/open_turn/RP-CCR/drive"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def once(source, needle, replacement):
    assert source.count(needle)==1,needle
    return source.replace(needle,replacement,1)


def generate():
    cpp=(PARENT/"rpccr_search_v1.cpp").read_text()
    end="std::hypot(ss[199*8]-goal[0],ss[199*8+1]-goal[1])+.08<=.45)"
    cpp=once(cpp,end,end[:-1]+"&&std::abs(std::remainder(ss[199*8+2]-goal[2],2*pi))<=.15)")
    with (HERE/"rpccr_search_v1.cpp").open("x") as f:
        f.write(cpp)
    src=(PARENT/"rpccr_aligned.py").read_text()
    src=once(src,"runs/v2294_aligned_curvature","runs/v2296_rpccr_pose_goal")
    src=once(src, "goal,wall_s=8.,max_expansions=200000):", "goal,wall_s=8.,max_expansions=200000,*,goal_yaw):")
    src=once(src,"stats=np.zeros(5);goal=np.ascontiguousarray(goal,float)",
            "stats=np.zeros(5);goal=np.ascontiguousarray(goal,float);goal_pose=np.ascontiguousarray([*goal,goal_yaw],float)")
    src=once(src,"packet['sim_time'],goal,wall_s,max_expansions", "packet['sim_time'],goal_pose,wall_s,max_expansions")
    src=once(src,"goal_source=code==0;safety=dict(cc)", """goal_source=code==0
 predicted_yaw_error=abs(math.remainder(states[-1,2]-goal_yaw,math.tau))
 if goal_source:cc['goal_yaw_after_stop']=predicted_yaw_error<=.15
 result['predicted_terminal_yaw_error_rad']=predicted_yaw_error
 safety=dict(cc)""")
    with (HERE/"rpccr_pose.py").open("x") as f:
        f.write(src)
    with (OUT/"TASKS.json").open("xb") as f:
        f.write((ROOT/"runs/v2294_aligned_curvature/TASKS.json").read_bytes())


def main():
    assert os.sched_getaffinity(0)=={4}
    generate()
    from rpccr_pose import construct

    input_file=EVIDENCE/"profile/RPCCR_LIVE_INPUTS.json"
    init=read(input_file)[0]
    assert init["native_tick"]==0
    context=dict(init,sim_time=0.,body_measured_at=0.,sent_at=0.,dynamic_discovered=False)
    setup=read(EVIDENCE/"vehicle/SETUP.json")
    task=read(OUT/"TASKS.json")["tasks"]["open_turn"]
    result=construct(setup,context,None,task["goal_xy"],wall_s=60,max_expansions=300000,
                     goal_yaw=task["goal_yaw"])
    checks=result.get("checks",{})
    controls=result.get("planned_body_requests",[])
    forward=bool(controls) and all(0<=v<=.1 and abs(w)<=v/1.32+1e-12 for v,w,_ in controls)
    binary,=(OUT/"analytical_cache").glob("*.so")
    proof={
        "admissible_full_pose_profile":bool(result.get("functional_goal_source")
                                           and result.get("passed") and forward),
        "status":result["status"],
        "physical_steps":0,"method":"RP-CCR","goal_yaw_rad":task["goal_yaw"],
        "new_terminal_predicted_yaw_error_rad":result.get("predicted_terminal_yaw_error_rad"),
        "new_terminal_goal_upper_m":result.get("terminal_goal_upper_m"),
        "minimum_predicted_clearance_m":result.get("minimum_raw_m"),
        "required_clearance_m":result["required_raw_m"],"original_checks_and_pose":checks,
        "expanded":result["expanded"],"new_actions":result.get("actions"),
        "forward_domain":forward,"binary_path":str(binary.relative_to(ROOT)),
        "binary_sha256":sha(binary),"saved_init_sha256":sha(input_file),
    }
    with (OUT/"REGRESSION.json").open("x") as f:
        json.dump(proof,f,indent=2,allow_nan=False)
    print(json.dumps(proof))


if __name__=="__main__":
    main()
