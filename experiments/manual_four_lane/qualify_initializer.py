"""One actual, source-recovered initializer qualification, ZERO integration.

This entry cannot run a navigation/provider/optimizer/replay/audit body. It
does not call production admission or fabricate the other five real gates.
The separate initializer result must pass before any algorithm can start.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback
import threading
from contextlib import ExitStack

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
BASE=R/'experiments/v2271_joined_initializer_recording_driver'
ROOT=R/'runs/manual_overnight_source_scope'
LANES={'PSF':0,'PCBF':1,'SCCR':2}
sha=lambda b:hashlib.sha256(b).hexdigest()


def main(method):
    if method not in LANES:raise ValueError('NO_PRIEST_SUBSTITUTE_INITIALIZER')
    sys.path[:0]=[str(HERE),str(BASE),str(R)]
    os.environ.update(PHASE_FILTER_METHOD=method,PHASE_TASK_ID='common_01',PHASE_REPO=str(R))
    from experiments.v2333_manual_four_cpu.resource_policy import install
    install(method)
    from experiments.v2334_four_lane_io.entry_support import receive,verify
    fds,ack=receive(method)
    spec=importlib.util.spec_from_file_location('context',HERE/'context.py')
    c=importlib.util.module_from_spec(spec);sys.modules['context']=c;spec.loader.exec_module(c)
    raw=(ROOT/'FROZEN_SOURCE_INPUTS.json.gz').read_bytes()
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    snapshot=load_snapshot(ROOT/'FROZEN_SOURCE_INPUTS.json.gz');files=snapshot['files']
    recovery=json.loads((ROOT/'ACTUAL_INPUT_RECOVERY.json').read_bytes())
    if (recovery.get('snapshot_sha256')!=sha(raw)
            or recovery.get('every_actual_remote_block_member_whole_index_SHA')is not True
            or not recovery.get('commit')or not recovery.get('release_id')):
        raise ValueError('ACTUAL_COMPLETE_INPUT_RECOVERY_REQUIRED_BEFORE_PACKAGE_IMPORTS')
    for name,h in files.items():
        if sha((R/name).read_bytes())!=h:raise ValueError('FROZEN_INPUT_CHANGED:'+name)
    c.SOURCE=ROOT;c.O=ROOT/'qualification'/method
    # Reuse immutable source metadata by explicit hash-pinned index reference;
    # never inherit a passed scientific gate or an old run's authority.
    binding_root=snapshot.get('method_binding_roots',{}).get(method)
    c.METHOD_SOURCE=(R/binding_root)if binding_root else ROOT/'methods'/method
    if not c.METHOD_SOURCE.is_relative_to(R/'runs')or '..'in c.METHOD_SOURCE.parts:
        raise ValueError('CANONICAL_REFERENCED_METHOD_BINDING_ROOT')
    out=c.O/'actual';task=json.loads((c.O/'PILOT_TASK.json').read_bytes())
    if snapshot.get('task_metadata_generated_from_frozen_registry')is True:
        from experiments.manual_four_lane.launch_initializer_qualification import qualification_task
        if task!=qualification_task(ROOT,method):raise ValueError('EXACT_FROZEN_REGISTRY_INITIALIZER_TASK_REQUIRED')
    window=json.loads((c.O/'WINDOW.json').read_bytes())
    if (window['boot_id']!=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
            or not 0<window['absolute_deadline_unix']-time.time()<=180
            or not(c.O/'ONCE.json').is_file()or task['method']!=method):
        raise ValueError('FRESH_ONCE_AND180S_INITIALIZER_ONLY_WINDOW')
    if not out.is_dir()or any(out.iterdir()):raise ValueError('FRESH_INITIALIZER_OUTPUT')
    aliases=snapshot['aliases']
    def safe_path(path):
        p=Path(path).absolute()
        if '..'in p.parts or not p.is_relative_to(R):raise ValueError('PHASE_ONLY_QUALIFICATION_INPUT')
        for a in (p,*p.parents):
            if a==R.parent:break
            if a.is_symlink():
                row=aliases[str(a.relative_to(R))];target=a.resolve()
                if (os.readlink(a)!=row['link']or target!=R/row['target']
                        or sha(target.read_bytes())!=row['sha256']):raise ValueError('QUALIFICATION_ALIAS_CHANGED')
        return p
    c.safe_path=safe_path;c.GLOBAL_LOCK_FDS=fds
    # Normal production source_prerequisites/admission are NOT replaced. Their
    # six real gates still fail in this process; only this initializer body is
    # admitted by a separate zero-integration firewall and recovered snapshot.
    result=dict(scope='ACTUAL_SOURCE_PINNED_ZERO_NATIVE_INITIALIZER_QUALIFICATION',
        method=method,passed=False,source_qualified=False,algorithm_starts=0,
        actual_native=0,navigation_queries=0,optimizer_calls=0,replay_native=0,
        scientific_audit_calls=0,formal48=0,initializer_attempts=0,
        internal_factory_models=None,internal_factory_NN_calls=None,
        scientific_source_sha256=snapshot['scientific_source_sha256'],
        source_snapshot_sha256=sha(raw),actual_recovery=recovery,
        actual_cpu=sorted(os.sched_getaffinity(0)),namespace_identity=ack,
        forbidden_integration_attempts=[],all_six_gates_required_before_algorithm=True)
    result['offline_constructor_geometry_calls']=0
    guard=None;instance=None;quota=None;stack=ExitStack();io=None
    start=time.monotonic()
    def alarm(*_):raise TimeoutError('ONCE180S_INITIALIZER_QUALIFICATION_DEADLINE')
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,window['absolute_deadline_unix']-time.time())
    blocked_names={'mj_step','mj_step1','mj_step2'}
    import types
    from experiments.v2264_derived_runtime_code_binding.code_identity import code_sha
    def original_function(path,name):
        b=path.read_bytes()
        if files[str(path.relative_to(R))]!=sha(b):raise ValueError('OFFLINE_CONSTRUCTOR_SOURCE_CHANGED')
        return next(x for x in compile(b,str(path),'exec',dont_inherit=True).co_consts if isinstance(x,types.CodeType)and x.co_name==name)
    geometric=R/'experiments/v855_renewal_worker/task_planner.py'
    certificate=R/'experiments/v855_renewal_worker/task_preflight.py'
    construction=R/'experiments/v855_renewal_worker/dynamic_scene.py'
    exact_geometry=[code_sha(original_function(p,n))for p,n in [(geometric,'search'),(certificate,'certify'),(construction,'setup')]]
    def constructor_geometry(frame):
        caller=frame.f_back;parent=caller.f_back if caller else None
        if caller is None or parent is None or [code_sha(x.f_code)for x in (frame,caller,parent)]!=exact_geometry:
            return False
        fields={'guard':.17,'budget':8.,'resolution':.05,'heading_bins':144,'dense_requested_guard':False,'work_limit':16000}
        if any(frame.f_locals.get(k)!=v for k,v in fields.items())or result['initializer_attempts']!=1 or result['offline_constructor_geometry_calls']!=0:
            raise BaseException('EXACT_OFFLINE_CONSTRUCTOR_GEOMETRY_LIMITS_REQUIRED')
        verify(fds);result['offline_constructor_geometry_calls']+=1
        return True
    def profile(frame,event,arg):
        if event=='c_call'and getattr(arg,'__name__','')in blocked_names:
            result['forbidden_integration_attempts'].append(getattr(arg,'__name__',''))
            raise BaseException('INITIALIZER_ONLY_FORBIDS_ALL_NATIVE_INTEGRATION')
        if event=='call':
            filename=frame.f_code.co_filename;name=frame.f_code.co_name
            if name=='minimize'or('/scipy/optimize/'in filename and name.startswith('_minimize')):
                raise BaseException('INITIALIZER_ONLY_FORBIDS_OPTIMIZER')
            if filename.startswith(str(HERE)+'/')and name in {'propose','run','make_provider'}:
                raise BaseException('INITIALIZER_ONLY_FORBIDS_ALGORITHM_BODY')
            if filename.startswith(str(R)+'/')and name in {'minimize','solve','predict','expand','search','replay','audit'}:
                if name!='search'or filename!=str(geometric)or not constructor_geometry(frame):
                    raise BaseException('INITIALIZER_ONLY_FORBIDS_METHOD_OR_REPLAY:'+name)
            if '/torch/optim/'in filename and name=='step':
                raise BaseException('NO_TRAINING_UPDATE_IN_QUALIFICATION')
    try:
        from experiments.v2302_integrated_psf_capability.guard import check_external
        check_external(c,files)
        sys.path.insert(0,str(R/'runs/v1491_priest_dependency_target/site'))
        import numpy as np
        import mujoco as mj
        from scipy.optimize import minimize
        # Importing the frozen actor backend grants no inference/model gate.
        # It prevents unregistered package-generated import fragments after
        # installation of the strict canonical-source code checker.
        import torch
        torch.set_num_threads(1)
        # Pinned ambient package imports only, before the repository guard.
        # SAC optimizer construction imports this lazily; it is not a model,
        # optimizer invocation, training update or a raw-exec exemption.
        import pstats
        import torch._dynamo
        import torch._dynamo.aot_compile
        import stable_baselines3
        import gymnasium
        import matplotlib
        if mj.mj_version()!=3009000 or mj.__version__!='3.9.0':raise ValueError('ACTUAL_MUJOCO_ABI')
        from experiments.manual_four_lane.owner_guard import build
        guard=build(c,files)
        def initializer_admission(actual_source,actual_recipes):
            verify(fds)
            if (actual_source!=files or actual_recipes!=guard.recipes
                    or time.time()>=window['absolute_deadline_unix']
                    or os.sched_getaffinity(0)!={LANES[method]}
                    or guard.owner!=(os.getpid(),threading.get_ident())):
                raise ValueError('RECOVERED_INITIALIZER_ONLY_AUTHORITY_CHANGED')
            return 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'
        guard.install(admission=initializer_admission);c.ACTIVE_EXEC_GUARD=guard
        from experiments.v2333_manual_four_cpu.quota import build as build_quota
        from experiments.v2333_manual_four_cpu.budget import GroupBudget
        import subprocess
        reservation=c.frozen(ROOT/'GROUP_RESERVATION.json',files)
        limit_path=snapshot.get('qualification_limits_paths',{}).get(method)
        limits=c.frozen(R/limit_path if limit_path else c.O/'LIMITS_DRAFT.json',files)
        def allocated(path):
            return int(subprocess.check_output(['du','-sx','-B1',str(path)],text=True,timeout=20).split()[0])
        cls,quota_proof=build_quota(method,GroupBudget(reservation['charged_before_group']),out,
            measure_own=lambda _:allocated(c.O))
        quota=cls(out,limits);quota.bind_external_names([]);quota.write_enforcement_active=True
        quota.prepare_grant(16*1024**2,phase='CANONICAL_INITIALIZER_PREPARATION',
            valid_for_s=180,external_writers=[])
        io=c.load('zero_native_actual_original_output_boundary',R/'experiments/v1436_pathlib_control_rename/bounded_io.py')
        stack.enter_context(io.OutputBoundary(out,quota.charge_write))
        stack.enter_context(io.native_model_saves(mj,quota.charge_write))
        # Keep the native firewall active through the original factory's own
        # profile lifetime, including profile restoration and teardown.
        native={name:getattr(mj,name)for name in blocked_names}
        def deny_step(*args,**kwargs):
            result['forbidden_integration_attempts'].append('blocked_public_step')
            raise BaseException('INITIALIZER_ONLY_ZERO_NATIVE')
        for name in blocked_names:setattr(mj,name,deny_step)
        sys.setprofile(profile)
        runtime=c.load('new_zero_native_qualification_runtime',BASE/'runtime_binding.py')
        bound=runtime.bind(out,window,'full',prepared_sources=files)
        physical=c.load('new_zero_native_qualification_physical',BASE/'physical_binding.py').physical_binding(out)
        old,Adapter,factory,replay=physical
        result['initializer_attempts']=1
        instance=factory.create_vehicle(out/'physics',task)
        if (instance.count!=0 or float(instance.d.time)!=0.or instance.rows or instance.commands
                or result['forbidden_integration_attempts']):raise ValueError('ZERO_NATIVE_INITIALIZER_NOT_ZERO')
        scene=c.load('zero_native_original_scene_contract',R/'experiments/v1089_route_scene_contract/contract.py')
        scene_proof=scene.verify_live(instance,task)
        initial={name:np.asarray(getattr(instance.d,name)).copy()for name in ('qpos','qvel','ctrl','mocap_pos','mocap_quat')}
        initial['time']=np.asarray(instance.d.time)
        if not all(np.isfinite(value).all()for value in initial.values()):raise ValueError('NONFINITE_INITIAL_STATE')
        target=out/'INITIAL_FULL_STATE.npz'
        quota.save_npz(target,initial,np)
        with target.open('rb')as f:os.fsync(f.fileno())
        with np.load(target,allow_pickle=False)as saved:
            if set(saved.files)!=set(initial)or any(saved[n].tobytes()!=initial[n].tobytes()for n in initial):
                raise ValueError('INITIAL_STATE_BYTE_READBACK')
        result.update(passed=True,initializer_returned=True,source_qualified=False,
            model_initializer_component_passed=True,scene=scene_proof,
            initial_state_sha256=sha(target.read_bytes()),initial_state_bytes=target.stat().st_size,
            initial_sensor_rows=len(instance.sensor_rows),ngeom=int(instance.m.ngeom),
            actual_body=list(instance.body()),runtime_cache=bound['cached_library_binding'],
            original_byte_quota=quota_proof,
            required_original_replay_and_independent_audit_still_not_qualified=True)
    except BaseException as error:
        result['first_error']=dict(type=type(error).__name__,repr=repr(error),traceback=traceback.format_exc())
    finally:
        sys.setprofile(None);signal.setitimer(signal.ITIMER_REAL,0)
        if instance is not None:
            try:instance.env.close()
            except BaseException as error:
                result['passed']=False;result['cleanup_error']=repr(error)
        result.update(closed=True,wall_s=time.monotonic()-start,
            actual_thread_affinities={p.name:sorted(os.sched_getaffinity(int(p.name)))for p in Path('/proc/self/task').iterdir()})
        raw=(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        try:
            if len(raw)>262144:raise ValueError('COMPLETE_INITIALIZER_REPORT_EXCEEDS256KIB')
            print('INITIALIZER_COMPLETE_REPORT='+raw.decode().rstrip(),flush=True)
            if quota is not None:
                quota.retire_grant();quota.prepare_grant(1024**2,
                    phase='COMPLETE_ZERO_TAIL_OR_CLOSURE',valid_for_s=30,external_writers=[])
            with(out/'RESULT.json').open('xb')as f:f.write(raw);f.flush()
            with(out/'RESULT.json').open('rb')as f:os.fsync(f.fileno())
        finally:
            stack.close()
            if guard is not None and guard.active:guard.restore();c.ACTIVE_EXEC_GUARD=None
            for fd in fds:os.close(fd)
        print(json.dumps(dict(method=method,passed=result['passed'],initializer_attempts=result['initializer_attempts'],
            algorithm_starts=0,actual_native=0,formal48=0,result_sha256=sha(raw))),flush=True)
    return 0 if result['passed']else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--method',required=True,choices=LANES)
    parser.add_argument('--source-root',type=Path,default=ROOT)
    args=parser.parse_args();ROOT=args.source_root.absolute()
    if ROOT.is_symlink()or not ROOT.is_relative_to(R/'runs')or '..'in ROOT.parts:
        raise ValueError('FRESH_PHASE_SOURCE_ROOT_ONLY')
    raise SystemExit(main(args.method))
