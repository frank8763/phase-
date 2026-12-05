"""Read actual MPPI turn decisions for physical progress and critic geometry."""
import json
import math
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2295_mppi_path_density"
V2291 = ROOT / "runs/v2291_comparison_development"


def main():
    assert os.sched_getaffinity(0)=={4}
    task=json.loads((V2291/"TASKS.json").read_text())["tasks"]["open_turn"]
    path=np.asarray(task["path"])
    spacing=float(np.linalg.norm(np.diff(path[:,:2],axis=0),axis=1).mean())
    rows=[json.loads(line) for line in (V2291/"open_turn/MPPI/drive/DECISIONS.jsonl").open()]
    captures=[row for row in rows if row["kind"]=="APPLY"]
    body=np.asarray([r["receipt"]["body"] for r in captures])
    cmds=np.asarray([r["command"] for r in captures])
    rear=body[:,:2] - .3*np.column_stack((np.cos(body[:,2]),np.sin(body[:,2])))
    goal_distances=np.linalg.norm(rear-path[-1,:2],axis=1)
    min_dist=float(goal_distances.min())
    offsets=np.linalg.norm(rear[:,None,:]-path[None,:,:2],axis=2).min(axis=1)
    travel=float(np.linalg.norm(np.diff(rear,axis=0),axis=1).sum())
    horizon=56*.05
    max_sample_travel=horizon*.1
    adapted_offset=int(.75*max_sample_travel/spacing)
    assert adapted_offset==8
    report={
      "actual_applied_calls":len(captures),"any_recorded_supervisor_brake":len(captures)!=len(rows),
      "min_rear_distance_to_goal_m":min_dist,"goal_angle_activation_radius_m":.5,
      "saved_calls_inside_goal_angle_radius":int(np.count_nonzero(goal_distances < .5)),
      "max_abs_measured_yaw_rad":float(np.max(np.abs(body[:,2]))),
      "target_yaw_rad":task["goal_yaw"],
      "median_applied_curvature_inverse_m":float(np.median(np.divide(cmds[:,1],cmds[:,0],out=np.zeros(len(cmds)),where=cmds[:,0]>0))),
      "maximum_applied_yaw_rate_rad_s":float(np.max(np.abs(cmds[:,1]))),
      "rear_travel_m":travel,"max_measured_rear_cross_track_m":float(offsets.max()),
      "registered_path_point_offset":20,"registered_offset_distance_m":20*spacing,
      "fastest_nominal_rollout_distance_m":max_sample_travel,
      "single_variant": {"path_align_offset":adapted_offset,"offset_distance_m":adapted_offset*spacing},
      "physical_steps":0,"tested_critic_dispatch":False,
    }
    with (OUT/"AUDIT.json").open("x") as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps(report))


if __name__=="__main__":
    main()
