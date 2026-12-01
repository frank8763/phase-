"""Freeze the new batch integration, without claiming any execution gate."""

import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import time

from experiments.manual_four_lane_batch.qualification import ROOT, R
from experiments.manual_four_lane_batch.native_response import SOURCE_ROOT
from experiments.manual_four_lane_batch.production_capacity import (
    CAPACITY_ROOTS, ProductionBudget, REMAINING_METHODS, REPAIRED_ROOT_NAME, RemainingProductionBudget, ROOT_NAME,
)


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def put(path, raw):
    if path.exists():
        if path.read_bytes()==raw:
            return
        assert not (ROOT/'FROZEN_SOURCE_INPUTS.json.gz').exists()
        previous=path.with_name(path.name+'.prefreeze_previous')
        revision=1
        while previous.exists():
            revision+=1
            previous=path.with_name(path.name+'.prefreeze_previous'+str(revision))
        path.rename(previous)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    assert os.sched_getaffinity(0)=={5}
    assert not (ROOT/'FROZEN_SOURCE_INPUTS.json.gz').exists()
    from experiments.v2334_four_lane_io.entry_support import Group
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    from experiments.manual_four_lane.source_scope import stable
    from experiments.manual_four_lane.source_dependencies import literal_closure
    from experiments.manual_four_lane.method_artifacts import body_binding
    from experiments.manual_four_lane.import_sources import descriptors,uncompilable_inputs
    from experiments.manual_four_lane.owner_budget import PREPARATION_CAP,SHARED_METADATA_CAP
    from experiments.manual_four_lane_batch.qualification import launcher, window
    from experiments.manual_four_lane.recording_qualification import driver_body,entry_body,quota_body
    from experiments.v2242_current_census_binding.census import verify_inventory
    from experiments.v2333_manual_four_cpu.budget import GroupBudget,LANES
    from experiments.manual_four_lane_batch.dual_budget import DualFilterBudget
    from experiments.manual_dec01_remaining.sccr_budget import SCOPE, SCCRQualificationBudget
    remaining = ROOT.name in REMAINING_METHODS
    active_methods = ('PSF','PCBF','SCCR')
    if remaining:
        authority = json.loads((ROOT/'AUTHORIZATION.json').read_bytes())
        start, close = window(authority)
        if time.time() >= start or time.time()+5410 > close:
            raise ValueError('REMAINING_PRODUCTION_QUALIFICATION_CANNOT_FIT')
        active_methods = tuple(authority['methods'])
    complete_capacity = ROOT.name in CAPACITY_ROOTS or remaining
    native_prediction = ROOT.name==SOURCE_ROOT or complete_capacity
    sccr_frame_qualification = ROOT.name in {
        'manual_dec01_sccr_frame_qualification', 'manual_dec01_sccr_frame_quota_qualification',
    }
    group=Group()
    try:
        parent=R/'runs/manual_four_lane_production_wire/FROZEN_SOURCE_INPUTS.json.gz'
        if ROOT.name=='manual_dec01_sensor_owner':
            parent=R/'runs/manual_dec01_repaired_four/FROZEN_SOURCE_INPUTS.json.gz'
        if sccr_frame_qualification or ROOT.name in {'manual_dec01_unified_filters','manual_dec01_progress_filters'}:
            parent=R/'runs/manual_dec01_sensor_owner/FROZEN_SOURCE_INPUTS.json.gz'
        if native_prediction:
            parent=R/'runs/manual_dec01_progress_filters/FROZEN_SOURCE_INPUTS.json.gz'
        if complete_capacity:
            parent=R/'runs/manual_dec01_native_filters/FROZEN_SOURCE_INPUTS.json.gz'
        if ROOT.name==REPAIRED_ROOT_NAME:
            parent=R/'runs'/ROOT_NAME/'FROZEN_SOURCE_INPUTS.json.gz'
        if remaining:
            parent=R/'runs'/REPAIRED_ROOT_NAME/'FROZEN_SOURCE_INPUTS.json.gz'
        old=load_snapshot(parent)
        names=set(old['files'])
        seeds=set()
        for directory in (R/'experiments/manual_four_lane',R/'experiments/manual_four_lane_batch'):
            for path in directory.glob('*.py'):
                name=str(path.relative_to(R));names.add(name);seeds.add(name)
        if sccr_frame_qualification:
            name='experiments/manual_dec01_remaining/sccr_budget.py'
            names.add(name)
            seeds.add(name)
        if ROOT.name == 'manual_dec01_sccr_frame_quota_qualification':
            names.add('runs/manual_dec01_remaining_readout/SCCR_QUOTA_REPAIR_CHECK.json')
        if remaining:
            names.add('runs/manual_dec01_follow_on_comparison/COHORT.json')
            names.add('experiments/manual_dec01_remaining/follow_on.py')
            for filename in ('priest_provider.py','priest_transport.py','priest_worker.py','priest_formal_audit.py',
                             'priest_online.py','sccr_budget.py','afternoon_peer.py','afternoon_capacity.py'):
                name='experiments/manual_dec01_remaining/'+filename
                names.add(name)
                seeds.add(name)
            dependency=R/'runs/manual_dec01_priest_causal_online_bootstrap/PRIEST_SOURCE.json'
            names.add(str(dependency.relative_to(R)))
            names.update(name for name in json.loads(stable(dependency))['files']
                         if name.startswith(('experiments/','runs/v14')))
            if ROOT.name in {'manual_dec01_priest_low_speed_production',
                             'manual_dec01_priest_low_speed_dependency_production'}:
                name='experiments/manual_dec01_remaining/priest_low_speed_regression.py'
                names.add(name)
                seeds.add(name)
            if ROOT.name=='manual_dec01_priest_signed_origin_production':
                name='experiments/manual_dec01_remaining/priest_signed_origin_regression.py'
                names.add(name)
                seeds.add(name)
                names.update(str((ROOT/name).relative_to(R)) for name in
                             ('RETAINED_ORIGIN_WIRE.json','RETAINED_ORIGIN_DIAGNOSIS.json'))
            if ROOT.name in {'manual_dec01_priest_departure_production','manual_dec01_priest_departure_profile_production',
                             'manual_dec01_priest_departure_straight_production',
                             'manual_dec01_priest_steering_transition_production'}:
                for filename in ('priest_departure.py','departure_gate.py','departure_supervisor.py'):
                    name='experiments/manual_dec01_remaining/'+filename
                    names.add(name)
                    seeds.add(name)
                names.update('experiments/manual_dec01_remaining/'+filename for filename in
                             ('DEPARTURE_PROTOCOL.md','priest_departure_readout.py'))
                names.update(str((ROOT/name).relative_to(R)) for name in
                             ('ADAPTER_DEPARTURE_READBACK.json','SIGTERM_PROVENANCE.json','SERVICE_ISOLATION_RESULT.json'))
                if ROOT.name.endswith(('_profile_production','_straight_production','_transition_production')):
                    names.add('experiments/manual_dec01_remaining/departure_isolation_probe.py')
                    names.update(str((ROOT/name).relative_to(R)) for name in
                                 ('PROFILE_ISOLATION_RESULT.json','PRIOR_HOST_REFUSAL.json'))
                if ROOT.name.endswith('_straight_production'):
                    names.update('experiments/manual_dec01_remaining/'+filename for filename in
                                 ('departure_archive_recovery.py','priest_departure_straight_readout.py'))
                    names.add(str((ROOT/'PRIOR_MOTION_REFUSAL.json').relative_to(R)))
                if ROOT.name.endswith('_transition_production'):
                    names.update('experiments/manual_dec01_remaining/'+filename for filename in
                                 ('departure_archive_recovery.py','DEPARTURE_TRANSITION_PROTOCOL.md','priest_transition_readout.py'))
                    names.add(str((ROOT/'TRANSITION_READBACK.json').relative_to(R)))
                departure=ROOT/'departure_qualification/PRIEST'/authority['departure_qualification_task']
                names.update(str((departure/name).relative_to(R)) for name in ('PILOT_TASK.json','LIMITS_DRAFT.json'))
        elif native_prediction or ROOT.name in {'manual_dec01_unified_filters','manual_dec01_progress_filters'}:
            path=ROOT/'QUALIFICATION_AUTHORIZATION.json'
            grant=json.loads(path.read_bytes())
            names.add(str(path.relative_to(R)))
            names.update(grant[key][method] for key in ('inputs','comparators') for method in ('PSF','PCBF'))
        if native_prediction:
            names.update({'experiments/v1160_safe_terminal_connection/SOURCE_FREEZE.json',
                          'experiments/v1159_bounded_steering_load/PARAMETERS.json',
                          'runs/v1159_bounded_steering_load/profile.so'})
        if complete_capacity:
            names.add(str((ROOT/'CAPACITY_PLAN.json').relative_to(R)))
            assignments=json.loads((ROOT/'AUTHORIZATION.json').read_bytes()).get(
                'formal_assignments',{'PSF':'common_02','PCBF':'common_01'})
            for method,assignment in assignments.items():
                for name in ('PILOT_TASK.json','LIMITS_DRAFT.json'):
                    names.add(str((ROOT/'assignments'/method/assignment/name).relative_to(R)))
            for path in (R/'experiments/manual_native_prediction_verification').glob('*.py'):
                names.add(str(path.relative_to(R)))
                seeds.add(str(path.relative_to(R)))
        from experiments.manual_dec01_memory import night
        if ROOT.name in night.BY_ROOT:
            matched=night.matched_sources(ROOT)
            names.update(matched)
            seeds.update(name for name in matched if name.endswith('.py'))
        names,closure=literal_closure(names,seeds=seeds)
        files={name:sha256(stable(R/name)).hexdigest() for name in sorted(names)}
        aliases=dict(old['aliases'])
        source_bytes=sum((R/name).stat().st_size for name in files)
        assert source_bytes<=200*1024**2
        # The prior package descriptor remains an immutable input. The live
        # qualification rehashes its external package/ELF tree independently.
        external=R/'runs/manual_four_lane_production_wire/EXTERNAL_BINDING.json'
        ext_target=external.resolve()
        alias=ROOT/'EXTERNAL_BINDING.json'
        relative=os.path.relpath(ext_target,ROOT)
        if alias.is_symlink():
            assert os.readlink(alias)==relative and alias.resolve()==ext_target
        else:
            assert not alias.exists()
            alias.symlink_to(relative)
        aliases[str(alias.relative_to(R))]=dict(link=relative,target=str(ext_target.relative_to(R)),sha256=sha256(ext_target.read_bytes()).hexdigest())
        files[str(alias.relative_to(R))]=sha256(ext_target.read_bytes()).hexdigest()
        files[str(ext_target.relative_to(R))]=files[str(alias.relative_to(R))]
        inventory=verify_inventory()
        actual=int(subprocess.check_output(['du','-sx','-B1',str(R/'runs')],timeout=30).split()[0])
        charged=max(actual,15011893248+PREPARATION_CAP+SHARED_METADATA_CAP)
        if remaining:
            budget=RemainingProductionBudget(charged,active_methods[0])
        else:
            cls=(SCCRQualificationBudget if sccr_frame_qualification else ProductionBudget if complete_capacity
                 else DualFilterBudget if native_prediction else GroupBudget)
            budget=cls(charged)
        reservation=dict(scope=('FRESH_ACTUAL_REMAINING_ONE_LANE_RESERVATION' if remaining else SCOPE if sccr_frame_qualification else
                                'FRESH_ACTUAL_MORNING_CAPACITY_RESERVATION' if complete_capacity else
                                'FRESH_ACTUAL_DUAL_FILTER_CAPACITY_RESERVATION' if native_prediction
                                else 'FRESH_ACTUAL_FOUR_LANE_CAPACITY_RESERVATION'),
            charged_before_group=charged,actual_original702_and5linktext_verified=True,
            actual_inventory=inventory,original_baseline=14873092096,
            preparation_cap_bytes=PREPARATION_CAP,shared_metadata_cap_bytes=SHARED_METADATA_CAP,
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
            cpu_by_method=LANES,budget=budget.report(),new_global_credit=0,algorithm_admission=False)
        if remaining:
            reservation['selected_method']=active_methods[0]
        aux={str((ROOT/'GROUP_RESERVATION.json').relative_to(R)):encoded(reservation)}
        aux[str((ROOT/'METHOD_BODY_BINDINGS.json.gz').relative_to(R))]=gzip.compress(encoded({
            m:body_binding(m,'PHREC1_BATCH',native_prediction and (remaining or m in {'PSF','PCBF'}))
            for m in active_methods}),mtime=0)
        imports={}
        for method in active_methods:
            parent_method='SCCR' if method=='PRIEST' else method
            p=R/'runs/manual_resource_pipe_source/methods'/parent_method/'IMPORT_BODY_BINDING.json'
            previous=json.loads(p.read_bytes())
            before={row['path']:row for row in previous['bodies']}
            after={row['path']:row for row in descriptors(method,files)}
            imports[method]=dict(parent_path=str(p.relative_to(R)),
                removed=sorted(set(before)-set(after)),
                changed=[row for name,row in sorted(after.items()) if before.get(name)!=row],
                uncompilable_archival_inputs=uncompilable_inputs(method,files))
        aux[str((ROOT/'IMPORT_BINDINGS.json.gz').relative_to(R))]=gzip.compress(encoded(imports),mtime=0)
        for name,raw in aux.items():files[name]=sha256(raw).hexdigest()
        authority=ROOT/'AUTHORIZATION.json'
        files[str(authority.relative_to(R))]=sha256(authority.read_bytes()).hexdigest()
        identity=sha256(encoded(dict(files=files,aliases=aliases))).hexdigest()
        binding_roots=old['method_binding_roots'].copy()
        qualification_limits=old['qualification_limits_paths'].copy()
        if remaining:
            binding_roots['PRIEST']=binding_roots['SCCR']
            qualification_limits['PRIEST']=qualification_limits['SCCR']
        snapshot=dict(scope='UNIFIED_BATCH_PRODUCTION_CANDIDATE',files=files,aliases=aliases,
            scientific_source_sha256=identity,capture_layout='PHREC1_BATCH',
            qualification_role='FIXED2200_PACKED_CAPTURE_REPLAY_PREFIX_AUDIT',
            online_algorithm_calls_allowed=0,task_metadata_generated_from_frozen_registry=True,
            method_binding_roots=binding_roots,
            qualification_limits_paths=qualification_limits,
            qualification_bodies_sha256=dict(driver=sha256(driver_body(active_methods[0] if remaining else 'SCCR' if sccr_frame_qualification else 'PSF','PHREC1_BATCH',native_prediction)).hexdigest(),
                entry=sha256(entry_body()).hexdigest(),quota=sha256(quota_body()).hexdigest(),
                launcher=sha256(launcher()).hexdigest()),
            source_qualified=False,complete_runtime_closure_qualified=False,
            fixed_stop_is_not_formal_capacity=True,source_bytes=source_bytes,
            previous_snapshot_path=str(parent.relative_to(R)),
            previous_snapshot_sha256=sha256(parent.read_bytes()).hexdigest(),
            created_unix=time.time())
        snapshot['complete_record_capacity']=complete_capacity
        if sccr_frame_qualification or native_prediction or ROOT.name in {'manual_dec01_sensor_owner','manual_dec01_unified_filters','manual_dec01_progress_filters'}:
            # Existing loader supports SHA-pinned inheritance. Full merged bytes
            # are still verified locally and transported in the fresh release.
            assert old['files'].keys() <= files.keys() and old['aliases'].keys() <= aliases.keys()
            snapshot.update(inherit_snapshot_path=str(parent.relative_to(R)),
                            inherit_snapshot_sha256=sha256(parent.read_bytes()).hexdigest(),
                            files={n:h for n,h in files.items() if old['files'].get(n)!=h},
                            aliases={n:v for n,v in aliases.items() if old['aliases'].get(n)!=v})
        packed=gzip.compress(encoded(snapshot),mtime=0)
        peak=sum((len(raw)+4095)//4096*4096 for raw in [packed,*aux.values()])+65536
        assert peak<=640*1024,'NEW_METADATA_FIXED_640KIB_UPPER'
        for name,raw in aux.items():put(R/name,raw)
        # Compile and register all three real guard universes before freezing
        # or spending any qualification once. No numerical imports/models.
        import sys
        sys.path[:0]=[str(R/'experiments/manual_four_lane'),
                      str(R/'experiments/v2271_joined_initializer_recording_driver')]
        os.environ['PHASE_FILTER_METHOD']='PSF'
        from experiments.manual_four_lane import context as context
        from experiments.manual_four_lane.owner_guard import build
        def safe_path(path):
            path=Path(path).absolute()
            if '..'in path.parts or not path.is_relative_to(R):
                raise ValueError('PREFREEZE_CANONICAL_SOURCE_ONLY')
            for link in (path,*path.parents):
                if link==R.parent:break
                if link.is_symlink():
                    row=aliases[str(link.relative_to(R))]
                    if (os.readlink(link)!=row['link'] or link.resolve()!=R/row['target']
                            or sha256(link.read_bytes()).hexdigest()!=row['sha256']):
                        raise ValueError('PREFREEZE_SOURCE_ALIAS_CHANGED')
            return path
        context.safe_path=safe_path
        context.SOURCE=ROOT;context.CAPTURE_LAYOUT='PHREC1_BATCH'
        if remaining:
            # The inactive guard selects the same layout as the pending core.
            # A live owner reads and verifies the actual frozen core on disk.
            context.frozen_core=lambda:(None,dict(complete_record_capacity=True,native_prediction_evidence=True))
        checks=[]
        for method in (('SCCR',) if sccr_frame_qualification else active_methods):
            context.METHOD=method
            context.METHOD_SOURCE=R/binding_roots[method]
            guard=build(context,files)
            checks.append(dict(method=method,derived_bodies=len(guard.derived),
                               inactive_guard_built=True))
        assert not any(name in sys.modules for name in ('numpy','mujoco','torch','scipy'))
        put(ROOT/'PREFREEZE_CHECKS.json',encoded(dict(checks=checks,numeric_imports=[],
                qualification_once_consumed=False,formal_starts=0)))
        put(ROOT/'FROZEN_SOURCE_INPUTS.json.gz',packed)
        core=dict(scope='MANUAL_FOUR_LANE_COMPLETE_SOURCE',index_format='sha256_bound_gzip',
            snapshot_sha256=sha256(packed).hexdigest(),scientific_source_sha256=identity,
            methods=['SCCR'] if sccr_frame_qualification else list(active_methods),capture_layout='PHREC1_BATCH',
            six_actual_gates_required=True,source_qualified=False)
        if native_prediction or ROOT.name=='manual_dec01_progress_filters':
            core['append_progress_records']=True
        if native_prediction:
            core['native_prediction_evidence']=True
        if complete_capacity:
            core['complete_record_capacity']=True
        put(ROOT/'SOURCE_FREEZE.json',encoded(core))
        print(json.dumps(dict(source_files=len(files),snapshot_bytes=len(packed),
            snapshot_sha256=core['snapshot_sha256'],source_sha256=identity,
            metadata_prehold_upper_bytes=peak,source_logical_bytes=source_bytes,
            original702_and5_freshly_verified=True,budget=budget.report(),
            qualification_once_consumed=False,formal_starts=0),sort_keys=True))
    finally:
        group.close()


if __name__=='__main__':
    main()
