"""Source evidence prevents asymmetrical information and a false universal block."""
import ast,hashlib,json,os,signal,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
inputs={};witness=[]
def read(name):
    p=R/name;raw=p.read_bytes();assert len(raw)<2*1024**2
    inputs[name]=hashlib.sha256(raw).hexdigest();return raw.decode()
def phrase(name,value):
    raw=read(name);assert value in raw
    line=next(i for i,s in enumerate(raw.splitlines(),1)if value in s)
    witness.append(dict(path=name,sha256=inputs[name],line=line,exact_source_phrase=value))
def literal(name,key):
    text=read(name)
    for n in ast.parse(text).body:
        if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id==key for t in n.targets):
            value=ast.literal_eval(n.value);witness.append(dict(path=name,sha256=inputs[name],line=n.lineno,literal_name=key,literal_value=value));return value
    raise AssertionError('LITERAL_MISSING:'+key)
def main():
    assert os.sched_getaffinity(0)=={5};signal.alarm(120)
    out=S/'EXECUTION_CONTRACT_SPLIT.json';assert not out.exists()
    protocol='experiments/v1805_common_algorithm_registry/PROTOCOL.md'
    phrase(protocol,'Input permissions only public static geometry and causal32ray measurements')
    phrase(protocol,'Same12 physicaltasks and originalV1281 success/safety/2200stop/actual-replay60000/init1/internalunknown')
    phrase(protocol,'Method-specific lower control caps are disclosed, no equalwork assertion')
    registry=json.loads(read('runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json'))
    assert registry['method_count']==10 and registry['task_count']==12
    tasks=registry['tasks'];assert len(tasks)==12
    # Source row schema is inspected, never guessed from a mechanism cohort.
    physical=[x['task']for x in tasks];assert all(x['native_limit']==60000 and x['stop_native']==2200 for x in physical)
    blocks=literal('experiments/v2223_common_union_producer/contract.py','BLOCKS')
    assert blocks['rendered_depth24']==24 and sum(blocks.values())==154
    phrase('experiments/v2237_continuous_depth_source/depth.py',"filename=f'SCCR_DEPTH_{k:06d}.npz'")
    phrase('experiments/v2237_continuous_depth_source/union_sampler.py',"maximum_frames=self.maximum_frames")
    phrase('experiments/v2237_continuous_depth_source/union_sampler.py',"UNQUALIFIED_CONTINUOUS_UNION_SOURCE_CONTEXT_CAPACITY_AND_AUDIT")
    phrase('experiments/v2151_psf_wrapper_identity_binding/context.py',"task['maximum_control_native']==12500")
    phrase('experiments/v2151_psf_wrapper_identity_binding/context.py',"task['exposed_full_route_development']")
    capacity=json.loads(read('runs/v2152_weekend_research_program/CAPACITY_AFTER_V2226_EXACT_CLEANUP.json'))
    closed=json.loads(read('runs/v2130_common_results_readout/RESULT.json'))
    assert sum(v['unexecuted']for v in closed['counts'].values())==48
    shape_bytes={str(width):64*64*width*(60000//5+1)for width in (4,8)}
    result=dict(status='SOURCE_CONTRACT_SPLIT_CONFIRMED_NOT_EXPERIMENT_OR_QUALIFICATION',checks_passed=True,
        original_group=dict(methods=10,tasks=12,remaining_methods=['SCCR','PRIEST','PSF','PCBF'],remaining_assignments=48,input_permission='public static geometry + causal32ray',native_limit=60000,complete_stop_native=2200,original_counts_unchanged=True),
        prospective_shared186_group=dict(not_implicitly_old_remaining48=True,all_ten_information_availability_must_be_requalified=True,additional_sensor_blocks=blocks,camera_required_by_this_producer=True,full_maximum_frames=12001,source_implementation_only=True),
        camera_capacity=dict(payload_bytes_by_float_bytes=shape_bytes,prospective_root_room_bytes=capacity['prospective_root_room_bytes'],both_payload_forecasts_above_room=all(v>capacity['prospective_root_room_bytes']for v in shape_bytes.values()),no_compression_credit=True,NOT_necessary_lower_bound_on_actual_compressed_files=True,excludes_canonical_metadata_exception_replay_and_transport=True,full_maximum_camera_scope_not_admitted=True),
        distinction=dict(PSF_development_normal_cap12500_not_formal60000=True,maximum_counter_cap_not_equal_work_or_guaranteed_duration=True,extra_information_cannot_be_added_only_to_pending_four=True,camera_envelope_does_not_prove_camera_independent_paths_impossible=True),
        implementation_queue=[dict(priority=1,branch='camera-independent original32 PSF/PCBF',work='Bind actual same nominal/frontend/roles and original complete recording/source/context/replay-independent auditor. Do not require optional full186 renderer. No current admission.'),dict(priority=2,branch='SCCR shared186',work='Separate declared information adaptation/new all-ten shared group; actual live sampler, assigned-scope complete camera+normal+exception capacity and real source dependency closure. No camera or policy rerun from cadence PASS.'),dict(priority=3,branch='PRIEST applicability',work='Keep old math and geometry scopes closed; any genuine new original-plant scope needs orientation/role disclosure and complete unchanged physical evidence. No inapplicability relabeled as measured failure.')],
        source_witnesses=witness,input_SHA256=inputs,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in C.iterdir()if p.suffix in('.py','.md')},
        all_new_paths_proven_impossible=False,overall_delegation_continues=True,new_Source_model_renderer_policy_physics_replay_scientific_audit_calls=0,physical_authorized=False,new_global_credit=0,created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=12288
    with out.open('xb')as f:f.write(raw)
    print(json.dumps(dict(status=result['status'],original_remaining=48,original_tasks=12,new_physical=0,bytes=len(raw))))
if __name__=='__main__':main()
