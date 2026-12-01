"""Actual isolated owner CLI; no gate, once, source or model is fabricated."""
import importlib.util
import json
import os
from pathlib import Path
import sys

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
BASE=R/'experiments/v2271_joined_initializer_recording_driver'
RUN_STAGE='BEFORE_SOURCE_ADMISSION'


def main():
    global RUN_STAGE
    sys.path[:0]=[str(HERE),str(BASE),str(R)]
    if 'context'in sys.modules:raise ValueError('OWNER_FRESH_CONTEXT_REQUIRED')
    spec=importlib.util.spec_from_file_location('context',HERE/'context.py')
    context=importlib.util.module_from_spec(spec);sys.modules['context']=context
    spec.loader.exec_module(context)
    from experiments.v2333_manual_four_cpu.resource_policy import install
    resources=install(context.METHOD)
    from experiments.manual_four_lane.native_affinity import install as seal_affinity
    seal_affinity()
    # Check all real prerequisites BEFORE obtaining an execution lock, reading
    # a possibly absent task, accepting a group lease or importing numerics.
    context.source_prerequisites()
    RUN_STAGE='SOURCE_ADMITTED_BEFORE_PHYSICAL_DRIVER'
    task=context.read(context.O/'PILOT_TASK.json')
    authority,window,source=context.admission(task)
    if context.METHOD=='PRIEST' and not context.native_prediction_selected():
        raise ValueError('PRIEST_FORMAL_COMPLETE_RECORD_SOURCE_REQUIRED')
    from experiments.v2334_four_lane_io.entry_support import receive,verify
    fds,ack=receive(context.METHOD)
    context.GLOBAL_LOCK_FDS=fds
    lease=None
    try:
        verify(fds)
        for n,h in source.items():
            if context.sha(R/n)!=h:raise ValueError('FRESH_OWNER_SOURCE_CHANGED:'+n)
        from experiments.v2302_integrated_psf_capability.guard import check_external
        check_external(context,source)
        # Numerical imports match the original production order, before the
        # repository exec hook. The source/external prerequisite gates remain.
        sys.path.insert(0,str(R/'runs/v1491_priest_dependency_target/site'))
        import numpy
        import mujoco
        from scipy.optimize import minimize
        import torch
        torch.set_num_threads(1)
        import pstats,torch._dynamo,torch._dynamo.aot_compile
        import stable_baselines3,gymnasium,matplotlib
        from experiments.manual_four_lane.owner_guard import install as install_guard
        lease=install_guard(context,authority,window,source)
        driver=context.load('manual_original_full_recording_driver',BASE/'driver.py')
        RUN_STAGE='PHYSICAL_DRIVER_ENTERED'
        result=driver.run()
        print(json.dumps(dict(scope='NEW_MANUAL_ORIGINAL_VEHICLE_OWNER',method=context.METHOD,
            actual_cpu=sorted(os.sched_getaffinity(0)),passed=result['passed'],
            actual_native=result.get('new_actual_native'),replay_native=result.get('own_replay_native'),
            whole_navigation_passed=result.get('whole_navigation_passed'),formal_tasks=0)),flush=True)
        return 0 if result['passed']else 1
    finally:
        if lease is not None and lease.active:lease.restore();context.ACTIVE_EXEC_GUARD=None
        context.GLOBAL_LOCK_FDS=()
        for fd in fds:os.close(fd)


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(scope='NEW_MANUAL_OWNER_CLI_REFUSAL',error=repr(error),
            passed=False,algorithm_starts=None if RUN_STAGE=='PHYSICAL_DRIVER_ENTERED'else 0,
            physical_native=None if RUN_STAGE=='PHYSICAL_DRIVER_ENTERED'else 0,
            stage=RUN_STAGE,actual_CPU=sorted(os.sched_getaffinity(0)),
            numerical_imports=sorted(n for n in ('numpy','mujoco','scipy','torch','jax')if n in sys.modules),
            note='Use original driver RESULT for any late-failure counts; this CLI creates no once claim')),flush=True)
        raise
