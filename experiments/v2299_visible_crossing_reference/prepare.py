"""Generate a scenario-only adapter while retaining the original native transplant."""
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/"runs/v2299_visible_crossing_reference"
EVIDENCE=ROOT/"runs/v2297_crossing_feasibility/VISIBLE_CROSSING.json"
ORIGINAL=ROOT/"experiments/v855_renewal_worker/dynamic_scene.py"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert os.sched_getaffinity(0)=={4}
    study=json.loads(EVIDENCE.read_text())
    tasks={}
    for row in study["cases"]:
        witness=next(item for item in row["geometrically_admitted_timing_pairs"]
                     if abs(item["phase_rad"]-math.pi/2)<=1e-12)
        start,goal=row["vehicle_start_xy"],row["vehicle_goal_xy"]
        w=witness["witness_wait_s"]
        assert witness["geometry_lower_m_with_half_s_wait_uncertainty"]>=.18
        path=np.column_stack((np.linspace(start[0]-.30,goal[0]-.30,113),np.full(113,start[1]),np.zeros(113)))
        tasks[row["id"]]=dict(task_id=row["id"],case_id="WEST_EAST",start_xy=start,start_yaw=0.,
                            goal_xy=goal,goal_yaw=0.,phase=witness["phase_rad"],
                            seed=10060001,actor=row["actor"],oracle_wait_s=w,path=path.tolist(),
                            actor_static_clearance_lower_m=row["actor_static_clearance_lower_m"],
                            nominal_clearance_lower_m=witness["geometry_lower_m_with_half_s_wait_uncertainty"],
                            normal_native_cap=8500,stop_native=2200,dynamic=True)
    with (OUT/"TASKS.json").open("x") as f:
        json.dump({"tasks":tasks,"screen_sha256":digest(EVIDENCE),"base_scene_sha256":digest(ORIGINAL)},
                  f,indent=2)
    original=ORIGINAL.read_text()
    start=original.index("    world=H.world_input")
    stop=original.index("    xml=Path(context['xml']);",start)
    replacement="""    import json, os
    task=ACTOR_TASK
    parameters=task['actor']
    assert parameters['radius_m']==RADIUS
    assert parameters['amplitude_m']==AMPLITUDE
    assert abs(parameters['omega_rad_s'] * AMPLITUDE - SPEED)<1e-12
    assert abs(float(env.inner.wheel_base)-.6)<1e-12
    assert abs(max_steer-.42722137342572125)<1e-12
    case_id=task['case_id']
    assert case_id==os.environ['PHASE_FIELD_CASE']
    assert abs(float(os.environ['PHASE_COURSE_PHASE'])-task['phase'])<1e-12
    anchor=np.asarray(parameters['anchor_xy'],float)
    axis=np.asarray(parameters['axis_xy'],float)
    assert abs(np.linalg.norm(axis)-1.)<1e-12
    start=[*env.data.qpos[:2],float(env.robot_yaw)]
    assert np.linalg.norm(np.asarray(start[:2])-task['start_xy'])<=1e-8
    assert abs(start[2]-task['start_yaw'])<=1e-8
    from_start=np.asarray([np.linalg.norm(anchor-np.asarray(start[:2]))])
    assert RADIUS+AMPLITUDE+1e-8<from_start[0]<3.0
    i=0
    clearance=np.asarray([task['actor_static_clearance_lower_m']+RADIUS+AMPLITUDE])
    protected_distance=np.asarray([np.linalg.norm(np.maximum(abs(anchor)-.8,0))])
    assert task['actor_static_clearance_lower_m']>=.15
    certificate={'qualification_version':'V2299_VISIBLE_CROSSING_GEOMETRY',
                 'nominal_lower_m':task['nominal_clearance_lower_m'],
                 'oracle_wait_s':task['oracle_wait_s'],
                 'construction_only':True,'actor_truth_input_to_online':False}
    assert certificate['nominal_lower_m']>=.18
    (Path(context['out'])/'ACTOR_PATCH_SELECTION.json').write_text(json.dumps({
        'actor_parameters':parameters,'phase_rad':task['phase'],
        'initial_actor_anchor_distance_m':float(from_start[0]),'certificate':certificate,
        'fixture':'VISIBLE_CROSSING','online_actor_truth':False},indent=2))
"""
    new=original[:start]+replacement+original[stop:]
    new=new.replace("AMPLITUDE=.25\nSPEED=.08","AMPLITUDE=1.10\nSPEED=.0715",1)
    new=new.replace("'new_course_id':'V706_ORIGINAL_FIELD_RANGE_ENTRY',"
                    "'scene_qualification_version':'V709_JOINT_GEOMETRY'",
                    "'new_course_id':'V2299_VISIBLE_CROSSING',"
                    "'scene_qualification_version':'V2299_VISIBLE_CROSSING_GEOMETRY'",1)
    with (HERE/"scene.py").open("x") as f:
        f.write(new)


if __name__=="__main__":
    main()
