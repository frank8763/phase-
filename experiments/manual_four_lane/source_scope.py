"""Fresh source-input selection without inheriting unrelated historical logs.

This is a conservative candidate input universe, NOT a qualified dependency
closure. It is deliberately broader than the runtime import graph. Model,
runtime, writer, original replay and independent-audit gates remain mandatory.
No old Source/solver/qualification once is invoked or extended.
"""
import hashlib
import json
import os
from pathlib import Path
import stat

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
LIMIT=200*1024**2


def stable(path):
    path=Path(path).absolute();resolved=path.resolve()
    if not path.is_relative_to(R)or not resolved.is_relative_to(R):
        raise ValueError('ONLY_CANONICAL_PHASE_SOURCE')
    a=resolved.stat()
    if not stat.S_ISREG(a.st_mode):raise ValueError('REGULAR_SOURCE_REQUIRED')
    raw=resolved.read_bytes();b=resolved.stat()
    signature=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    if signature(a)!=signature(b)or len(raw)!=a.st_size:
        raise ValueError('SOURCE_CHANGED_WHILE_READING')
    return raw


def select():
    from experiments.v2302_integrated_psf_capability.source_evidence import inherited
    parent,parent_raw,old=inherited()
    names=set()
    for name in old:
        path=R/name;size=path.stat().st_size
        if name.startswith(('current/','runtime/')):
            names.add(name)
        elif name.startswith('experiments/'):
            if path.suffix=='.py'or(path.suffix in {'.json','.cpp','.h','.hpp','.yaml','.npy','.npz'}and size<=1048576):
                names.add(name)
        elif name.startswith('runs/v1491_priest_dependency_target/site/scipy/')and path.suffix=='.py':
            names.add(name)
    # Include the actual new entry, all its producers, and the original
    # initializer's two exact cached binaries. These bytes are source inputs,
    # never a fresh cache/solver/initializer call.
    for directory in (HERE,R/'experiments/v2333_manual_four_cpu',R/'experiments/v2334_four_lane_io'):
        names.update(str(p.relative_to(R))for p in directory.glob('*.py'))
    # The inherited November27 manifest predates the joined initializer and
    # auditor. Include their real newer source universe before any fresh once.
    for directory in (R/'experiments').iterdir():
        version=directory.name.split('_')[0][1:]
        if not version.isdigit()or not 2152<=int(version)<=2334:continue
        names.update(str(p.relative_to(R))for p in directory.rglob('*')
            if p.is_file()and '__pycache__'not in p.parts
            and p.suffix in {'.py','.json','.cpp','.h','.hpp','.gz'}
            and p.stat().st_size<=2097152)
    names.update(['tools/isolate.py','run_phase.sh',
        'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json',
        'runs/v2152_weekend_research_program/V2306_IMMUTABLE_INPUT_REFERENCES.json.gz',
        'runs/v1635_original_cached_backends/analytical_rebuilt.so',
        'runs/v1281_partial_reconnection_fixed24/analytical_cache/1d946e4ed4b6172d3b54.so',
        'runs/v1063_entry_preparation_20261111/mesa_runtime/usr/lib/x86_64-linux-gnu/libOSMesa.so.8.0.0'])
    # The original policy's dependency-readiness descriptors remain exact old
    # inputs. Reading them does not repeat their closed qualification scopes.
    for name in ['ENVIRONMENT_READINESS.json','ENVIRONMENT_LAZY_DEPENDENCIES.json','LAZY_IMPORT_READINESS.json']:
        names.add('runs/v2165_sccr_dual_actor_component/'+name)
    from experiments.manual_four_lane.source_dependencies import literal_closure
    # Expand from the actual new entry/runtime and its observed legacy import
    # chain. Traversing every retired experiment's optional data references
    # would add unrelated historical corpora to a runtime input closure.
    seeds={n for n in names if n.endswith('.py')and n.startswith((
        'experiments/manual_four_lane/','experiments/v2271_joined_initializer_recording_driver/',
        'experiments/v2280_full_initializer_guard_lifetime/','experiments/v2302_integrated_psf_capability/'))}
    seeds.update(n for n in names if n in {
        'current/runner.py','experiments/v1281_partial_reconnection_fixed24/worker_context.py',
        'experiments/v1180_fresh_recovery_chain/chain_tools.py',
        'experiments/v1179_frozen_recovery_native/recovery_tools.py',
        'experiments/v1160_safe_terminal_connection/search.py',
        'experiments/v1121_coupled_route_night/bindings.py',
        'experiments/v1067_causal_replan_brake_reserve/kernel.py',
        'experiments/v1046_retreat_entry_timed_route/geometry_model.py',
        'experiments/v1023_dense_input_route/geometry_model.py',
        'experiments/v1022_full_route_planner/full_route.py'})
    names,dependency_graph=literal_closure(names,seeds=seeds)
    files={};aliases={};total=0;changed_from_parent=[]
    for name in sorted(names):
        path=R/name;raw=stable(path);total+=len(raw)
        if total>LIMIT:raise ValueError('CANDIDATE200MIB_UNCOMPRESSED_BOUND')
        h=hashlib.sha256(raw).hexdigest();files[name]=h
        if name in old and h!=old[name]:changed_from_parent.append(name)
        for q in (path,*path.parents):
            if q==R.parent:break
            if q.is_symlink():
                target=q.resolve()
                if not target.is_relative_to(R)or not target.is_file():
                    raise ValueError('SOURCE_ALIAS_MUST_TARGET_PHASE_FILE')
                aliases[str(q.relative_to(R))]=dict(link=os.readlink(q),
                    target=str(target.relative_to(R)),sha256=hashlib.sha256(stable(target)).hexdigest())
                target_name=str(target.relative_to(R))
                if target_name not in files:files[target_name]=aliases[str(q.relative_to(R))]['sha256']
    metadata=json.dumps(dict(files=files,aliases=aliases),sort_keys=True,separators=(',',':')).encode()
    return dict(scope='FRESH_CONSERVATIVE_SOURCE_INPUT_UNIVERSE_NOT_RUNTIME_QUALIFICATION',
        files=files,aliases=aliases,logical_regular_bytes=total,logical_files=len(files),
        input_index_bytes=len(metadata),input_index_sha256=hashlib.sha256(metadata).hexdigest(),
        inherited_index_path=str(parent.relative_to(R)),inherited_index_sha256=hashlib.sha256(parent_raw).hexdigest(),
        inherited_index_files=len(old),changed_inputs_from_parent=changed_from_parent,
        candidate_contains_historical_run_journals=False,complete_runtime_closure_qualified=False,
        external_package_and_ELF_closure_qualified=False,actual_source_recovery=False,
        literal_dependency_graph=dependency_graph,
        all_six_real_prerequisites_required=True,algorithm_starts=0,formal48=0)


if __name__=='__main__':
    if os.sched_getaffinity(0)!={5}:raise ValueError('CPU5_SOURCE_IO_ONLY')
    result=select()
    print(json.dumps({k:v for k,v in result.items()if k not in {'files','aliases'}},sort_keys=True))
