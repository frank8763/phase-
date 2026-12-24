import os
os.environ.update(MUJOCO_GL='osmesa',PYOPENGL_PLATFORM='osmesa',LIBGL_ALWAYS_SOFTWARE='1',GALLIUM_DRIVER='llvmpipe',LP_NUM_THREADS='1',MESA_GLTHREAD='false',MESA_SHADER_CACHE_DISABLE='true')
import mujoco as mj
from mujoco.rendering.classic.gl_context import GLContext
assert GLContext.__module__=='mujoco.osmesa' and hasattr(mj,'Renderer')
"""Execute a prelisted direction and timing proposal arm from the common reset."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
sys.path.insert(0, str(ROOT))
from experiments.v2889_confirmation_g3_development_entry import check as arm
sys.path.insert(0,str(HERE.parent/'v3323_local_margin'))
from shoot_backend import RecoveryBackend as MeasuredBackend
import shoot_backend
assert shoot_backend.HERE==HERE
from scheduler import execute

def run_arm(layout_id, arm_flag):
    case=layout_id
    layout_id,phase=case.split('_')
    folder = OUT / (case+"_"+arm_flag)
    drive = folder / "drive"
    folder.mkdir()
    drive.mkdir()
    arm.ASSIGNMENT = f"{layout_id}_dynamic_{phase}__RP-CCR"
    manifest={}
    runner,driver,fixed,policy=arm.entry.contracts()
    layout=arm.read(OUT/'REGISTRATION.json')['layouts'][layout_id]
    task=arm.read(OUT/'TASKS.json')['tasks'][case]
    assert task['layout_id']==layout_id and task['task_id']==f'{layout_id}_dynamic_{phase}'
    binding = arm.entry.inputs.evaluator_inputs(layout, task, "")
    arm.save(drive/"PUBLIC_TASK.json", {k: task[k] for k in
             ("layout_id","task_id","goal_xy","goal_yaw","path","method")})
    arm.save(drive/"PUBLIC_MAP.json",layout["known"])
    vehicle = arm.dynamic_plant.create(driver,drive,task,layout["known"],binding["sensor"],binding["actor"])
    try:
        public = runner.worker.public_setup(arm.read(vehicle.out/"SETUP.json"))
        with (drive/"DECISIONS.jsonl").open("xb") as stream:
            def emit(row):
                stream.write(arm.entry.inputs.encode(row))
                stream.flush()
            with MeasuredBackend(vehicle,public,fixed,task,task["method"],OUT,manifest,emit) as backend:
                backend.query_policy=False
                backend.enabled=False
                backend.setup_forecast((runner,driver,fixed,policy))
                outcome = execute(backend,task,task["method"],True,emit)
        stats = vehicle.finish()
        assert stats["actual_native"] == stats["fully_recorded_native"] == stats["root_guard_native_count"]
        assert stats["minimum_actual_clearance_m"] >= .15 and stats["bad_contacts"] == 0
        from qualify_capability import replay_capability
        replay = replay_capability(vehicle)
        arm.save(drive/"REPLAY.json",replay)
        assert replay["passed"] and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0
        assert replay["replay_native"] == vehicle.count and replay["contact_mismatched_ticks"] == 0
        subprocess.run([sys.executable,"-B",str(HERE/"audit.py"),str(drive),
                        'NONE'],check=True)
        audit = arm.read(drive/"CAUSAL_AUDIT.json")
        pair=dict(assignment=arm.ASSIGNMENT,arm=arm_flag,algorithm_variant='R4c_tail' if arm_flag=='full' else 'S05_reverse',new_layout=case.startswith('G'))
        assert audit["passed"] and audit["native_ticks"] == vehicle.count
        arm.save(drive/"RESULT.json",dict(**outcome,**pair,goal_distance_m=stats["goal_distance_m"],
                         minimum_clearance_m=stats["minimum_actual_clearance_m"],bad_contacts=0))
    finally:
        if vehicle.count and not hasattr(vehicle,"finished_summary"):
            vehicle.finish()


def main():
    assert os.sched_getaffinity(0)=={int(os.environ['PHASE_ARM_CPU'])} and int(os.environ['PHASE_ARM_CPU']) in (*range(8),*range(16,24)) and os.environ["PHASE_REPO"] == str(ROOT)
    assert int(os.environ["PHASE_HOST_NET_INODE"]) != Path("/proc/self/ns/net").stat().st_ino
    assert os.sched_getscheduler(0)==os.SCHED_IDLE
    case,raw_flag=sys.argv[1:]
    assert raw_flag in ('full','shooting')
    os.environ['Q3_REENTRY_ARM']='tail'
    os.environ['Q3_GROUP']='reverse'
    flag=raw_flag
    os.environ['PHASE_RECOURSE']='fixed'
    os.environ['PHASE_LOCAL_ARM']='full'
    os.environ['PHASE_FORECAST_ARM']='full'
    os.environ['PHASE_PROPOSAL_ARM']=flag
    assert case in arm.read(OUT/'TASKS.json')['tasks']
    for name, expected in arm.read(OUT/"FREEZE.json")["files"].items():
        assert sha256((ROOT/name).read_bytes()).hexdigest()==expected, name
    for name,expected in arm.read(OUT/'INPUT_HASHES.json').items():
        assert sha256((ROOT/name).read_bytes()).hexdigest()==expected
    run_arm(case,raw_flag)
    result=arm.read(OUT/(case+'_'+raw_flag)/'drive/RESULT.json')
    print(result,flush=True)
    assert result["classification"]!="technical_censor"


if __name__ == "__main__":
    main()
