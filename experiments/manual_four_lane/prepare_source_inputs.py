"""Freeze one candidate source snapshot for real startup qualification only.

All six real gates remain required before an algorithm. This program never
creates SOURCE_QUALIFICATION, REMOTE_READY_RECEIPT or production admission.
It reads installed dependency bytes without importing numerical packages.
"""
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

from experiments.manual_four_lane.source_scope import select,stable,R,HERE
from experiments.manual_four_lane.method_artifacts import body_binding
from experiments.manual_four_lane.import_sources import descriptors,uncompilable_inputs

ROOT=R/'runs/manual_overnight_source_scope'
sha=lambda b:hashlib.sha256(b).hexdigest()
encoded=lambda v:(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def put_new(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb')as f:
        if f.write(raw)!=len(raw):raise OSError('SOURCE_INPUT_SHORT_WRITE')
        f.flush();os.fsync(f.fileno())


def package_binding():
    roots=[];extra={}
    # These are environmental package bindings, not a portable restoration of
    # their binaries or a claim that constructor/runtime ABI gates have passed.
    for name in ('numpy','mujoco','torch','stable_baselines3','gymnasium','matplotlib','OpenGL','PIL','cv2','cloudpickle','pandas'):
        spec=importlib.util.find_spec(name)
        if spec is None or spec.origin is None:continue
        path=Path(spec.origin).resolve();root=path.parent
        rows=[(str(p.relative_to(root)),p.stat().st_size,sha(p.read_bytes()))
              for p in sorted(root.rglob('*'))if p.is_file()and not p.is_symlink()]
        roots.append(dict(root=str(root),tree_sha256=sha(json.dumps(rows,separators=(',',':')).encode()),
            regular_files=len(rows),actual_bytes_hashed=sum(x[1]for x in rows)))
    # The fixed vendored SciPy is the original selected optimizer dependency.
    for root in (R/'runs/v1491_priest_dependency_target/site/scipy',
                 R/'runs/v1491_priest_dependency_target/site/scipy.libs'):
        rows=[(str(p.relative_to(root)),p.stat().st_size,sha(p.read_bytes()))
              for p in sorted(root.rglob('*'))if p.is_file()and not p.is_symlink()]
        roots.append(dict(root=str(root),tree_sha256=sha(json.dumps(rows,separators=(',',':')).encode()),
            regular_files=len(rows),actual_bytes_hashed=sum(x[1]for x in rows)))
    env=R/'runs/v2165_sccr_dual_actor_component'
    for name in ('ENVIRONMENT_READINESS.json','ENVIRONMENT_LAZY_DEPENDENCIES.json','LAZY_IMPORT_READINESS.json'):
        data=json.loads((env/name).read_bytes())
        for field in ('loaded_python_file_sha256','loaded_native_library_sha256','python_or_native_files'):
            for text,expected in data.get(field,{}).items():
                p=Path(text).resolve()
                if not(p.is_relative_to(Path(os.sys.prefix).resolve())or p.is_relative_to(Path('/usr/lib').resolve())or p.is_relative_to(R)):
                    raise ValueError('DEPENDENCY_OUTSIDE_PHASE_OR_INSTALLED_RUNTIME')
                actual=sha(p.read_bytes())
                if actual!=expected:raise ValueError('OLD_ACTOR_ENVIRONMENT_INPUT_CHANGED:'+str(p))
                extra[str(p)]=actual
    return dict(package_roots=roots,resolved_extra_libraries=[dict(path=p,sha256=h)for p,h in sorted(extra.items())],
        actual_local_package_bytes_checked=True,external_environment_remotely_restored=False,
        package_ABI_and_model_source_qualification=False)


def main():
    if os.sched_getaffinity(0)!={5}:raise ValueError('CPU5_SOURCE_PREPARATION')
    target=ROOT/'FROZEN_SOURCE_INPUTS.json.gz'
    if target.exists():raise ValueError('FROZEN_SNAPSHOT_NO_DUPLICATE_PREPARATION')
    from experiments.v2334_four_lane_io.entry_support import Group
    group=Group()
    try:
        start=time.time();selected=select();files=selected['files'];aux={}
        def add(path,value):aux[str(path.relative_to(R))]=encoded(value)
        external=package_binding();add(ROOT/'EXTERNAL_BINDING.json',external)
        from experiments.v2242_current_census_binding.census import verify_inventory
        inventory=verify_inventory()
        actual=int(subprocess.check_output(['du','-sx','-B1',str(R/'runs')],timeout=30).split()[0])
        charged=max(actual,15011893248+8388608+8388608)
        from experiments.v2333_manual_four_cpu.budget import GroupBudget,LANES
        budget=GroupBudget(charged)
        reservation=dict(scope='FRESH_ACTUAL_FOUR_LANE_CAPACITY_RESERVATION',
            charged_before_group=charged,actual_original702_and5linktext_verified=True,
            actual_inventory=inventory,original_baseline=14873092096,
            preparation_cap_bytes=8388608,shared_metadata_cap_bytes=8388608,
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),cpu_by_method=LANES,
            budget=budget.report(),new_global_credit=0,algorithm_admission=False)
        add(ROOT/'GROUP_RESERVATION.json',reservation)
        p=R/'runs/v2152_weekend_research_program/V2306_IMMUTABLE_INPUT_REFERENCES.json.gz'
        raw=p.read_bytes()
        if sha(raw)!='ecee454acf31379592565c48974f61f1cbe16e8a69351f9758548a5b3e3614ce':raise ValueError('ORIGINAL_RECIPE_INPUT_SHA')
        recipes=json.loads(gzip.decompress(raw))['recipe_manifest']
        if len(recipes['recipes'])!=11 or recipes['guard_installed']or recipes['full_runtime_closure_qualified']:
            raise ValueError('EXACT11_UNQUALIFIED_RECIPE_INPUT')
        callback=json.loads((HERE.parent/'v2302_integrated_psf_capability/COLD_CALLBACK_ELF_BINDING.json').read_bytes())
        registry=json.loads((R/'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json').read_bytes())
        original=next(x['task']for x in registry['tasks']if x['task']['task_id']=='common_01')
        limits=json.loads((R/'runs/v2137_psf_progress_control/components/PSF/LIMITS_DRAFT.json').read_bytes())
        limits.update(storage_limit_bytes=17179869184,maximum_actual_native=0,maximum_replay_native=0)
        for method in ('PSF','PCBF','SCCR'):
            directory=ROOT/'methods'/method
            add(directory/'DERIVED_CODE_RECIPES.json',recipes)
            add(directory/'MANUAL_BODY_BINDING.json',body_binding(method))
            add(directory/'IMPORT_BODY_BINDING.json',dict(method=method,bodies=descriptors(method,files),
                uncompilable_archival_inputs=uncompilable_inputs(method,files)))
            add(directory/'NATIVE_CALLBACK_ELF_BINDING.json',callback)
            own=ROOT/'qualification'/method
            task=dict(original,method=method,run_root=str(own),output=str(own/'actual'),
                run_id='manual-source-initializer-'+method+'-common01',
                initializer_qualification_only=True,models_authorized_for_navigation=False)
            add(own/'PILOT_TASK.json',task);add(own/'LIMITS_DRAFT.json',limits)
        for name,raw in aux.items():files[name]=sha(raw)
        identity=sha(encoded(dict(files=files,aliases=selected['aliases'])))
        snapshot=dict(scope='IMMUTABLE_INPUT_SNAPSHOT_FOR_ZERO_NATIVE_SOURCE_QUALIFICATION',
            files=files,aliases=selected['aliases'],scientific_source_sha256=identity,
            source_qualified=False,complete_runtime_closure_qualified=False,
            all_six_real_prerequisites_required_before_algorithm=True,
            development_gate_order_exception_approved=False,algorithm_starts=0,formal48=0,
            created_unix=start,source_input_bytes=selected['logical_regular_bytes'])
        packed=gzip.compress(encoded(snapshot),mtime=0)
        future=sum(((len(raw)+4095)//4096)*4096 for raw in aux.values())+((len(packed)+4095)//4096)*4096
        current=sum(p.lstat().st_blocks*512 for p in [ROOT,*ROOT.rglob('*')])
        if future+current+64*4096>3145728:raise ValueError('SOURCE_METADATA_EXCEEDS3MIB_PREHOLD')
        for name,raw in aux.items():put_new(R/name,raw)
        put_new(target,packed)
        print(json.dumps(dict(scientific_source_sha256=identity,snapshot_sha256=sha(packed),
            files=len(files),aliases=len(selected['aliases']),source_input_bytes=selected['logical_regular_bytes'],
            snapshot_bytes=len(packed),new_metadata_allocated_upper=future,external_package_roots=len(external['package_roots']),
            extra_dependency_files=len(external['resolved_extra_libraries']),actual_inventory=inventory,
            budget=budget.report(),algorithm_starts=0,formal48=0,source_qualified=False,wall_s=time.time()-start),sort_keys=True))
    finally:group.close()


if __name__=='__main__':main()
