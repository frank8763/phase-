"""Actual saved compiled-array/source readout, no original module execution."""
import ast,hashlib,json,os,sys,time
from pathlib import Path
from types import SimpleNamespace
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program'
sys.path.insert(0,str(C))
from normal_contract import from_catalog,prefix_and_closure_bytes

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def method(path,owner,name):
    tree=ast.parse(path.read_bytes());cls=next(n for n in tree.body if isinstance(n,ast.ClassDef)and n.name==owner)
    return next(n for n in cls.body if isinstance(n,ast.FunctionDef)and n.name==name)
def witness(path,node):
    return dict(path=str(path.relative_to(R)),file_sha256=sha(path),function=node.name,line=node.lineno,end_line=node.end_lineno,
                function_AST_sha256=hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest())
def main():
    assert os.sched_getaffinity(0)=={0};out=S/'NORMAL_SUPPORT_CAPTURE.json';assert not out.exists()
    vehicle=R/'experiments/v858_nav2_verified/vehicle.py';catalog=R/'runtime/mk-mini/experiments/phase_rpccr_p0b76_online_gate_v1/contact_contract.py'
    check=method(vehicle,'Vehicle','check');step=method(vehicle,'Vehicle','step');classify=method(catalog,'GeometryCatalog','classify')
    contactappend=next(i for i,n in enumerate(check.body)if isinstance(n,ast.Expr)and 'self.contacts.append(' in ast.unparse(n))
    badassert=next(i for i,n in enumerate(check.body)if isinstance(n,ast.Assert)and 'bad == 0' in ast.unparse(n.test))
    assert contactappend<badassert
    callcheck=next(i for i,n in enumerate(step.body)if isinstance(n,ast.Try)and 'self.check()' in ast.unparse(n))
    rowappend=next(i for i,n in enumerate(step.body)if isinstance(n,ast.Expr)and 'self.rows.append(' in ast.unparse(n))
    assert callcheck<rowappend
    forbidden={'robot_obstacle_contact','robot_obstacle_penetration','unknown_contact','robot_self_contact'}
    bad=next(n for n in check.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='bad'for t in n.targets))
    badlabels={n.value for n in ast.walk(bad)if isinstance(n,ast.Constant)and isinstance(n.value,str)}-{'contact_type'}
    assert badlabels==forbidden
    possible={n.value for n in ast.walk(classify)if isinstance(n,ast.Constant)and isinstance(n.value,str)}& (forbidden|{'ground_support'})
    assert possible==forbidden|{'ground_support'} and possible-forbidden=={'ground_support'}
    geometry=S/'COMPILED_GEOM_BYTE_READOUT.json';abi=S/'MODEL_ABI_READOUT.json'
    g=json.loads(geometry.read_bytes());a=json.loads(abi.read_bytes());s=a['scalar_values']
    assert g['ngeom']==s['ngeom']==53 and g['nflex']==g['explicit_pair_count']==g['nplugin']==0
    assert s['nq']==20 and s['nv']==19 and s['nu']==11 and s['nmocap']==1
    entries=[]
    for i,(kind,body,typ,aff)in enumerate(zip(g['geom_type_codes'],g['geom_body_ids'],g['geom_contype'],g['geom_conaffinity'])):
        category='robot' if body in g['compiled_robot_subtree_ids'] else 'support' if g['geom_names'][i]=='floor' else 'obstacle'
        entries.append(dict(geom_id=i,geom_type=kind,contype=typ,conaffinity=aff,category=category))
    model=SimpleNamespace(ngeom=53,nflex=0,npair=0,nplugin=0,nq=20,nv=19,nu=11,nmocap=1,
                          geom_type=g['geom_type_codes'],geom_contype=g['geom_contype'],geom_conaffinity=g['geom_conaffinity'])
    envelope=from_catalog(model,dict(geoms=entries))
    assert envelope.successful_contact_upper==69 and len(envelope.robot_ids)==26 and envelope.support_ids==(0,)
    assert envelope.raw_state_row==480 and envelope.nplus1_row==464
    bounds={str(n):prefix_and_closure_bytes(envelope,n)for n in [0,2400,60000]}
    for value in bounds.values():
        value['with_unchanged_exception_reservation']=value['sufficient_total']+57511936
        value['fits_EMPTY_scope_ceiling_128090112']=value['with_unchanged_exception_reservation']<=128090112
    assert bounds['2400']['fits_EMPTY_scope_ceiling_128090112']
    assert not bounds['60000']['fits_EMPTY_scope_ceiling_128090112']
    # The real composition is source-bound: wrapper assignment precedes parent
    # attachment; parent publishes it before recorder captures vehicle.step.
    binding=C/'driver_binding.py';attach=method(binding,'RecordingGate','attach_initial');texts=[ast.unparse(n)for n in attach.body]
    assert next(i for i,t in enumerate(texts)if t=='self.original_step = checked_step')<next(i for i,t in enumerate(texts)if t.startswith('return super().attach_initial'))
    prior=R/'experiments/v2251_cold_recording_adoption/driver_binding.py';parent=method(prior,'RecordingGate','attach_initial')
    parent_text=ast.unparse(parent);assert parent_text.index('self.vehicle.step = self.original_step')<parent_text.index('self.recorder = ContactExceptionCapture(')
    observer=R/'experiments/v2231_all_exception_capture/observer.py';init=method(observer,'AllExceptionCapture','__init__');init_text=ast.unparse(init)
    assert init_text.index('self.original_step = vehicle.step')<init_text.index('vehicle.step = self.step')
    sources=[p for p in C.iterdir()if p.suffix in {'.py','.md'}]
    result=dict(checks_passed=True,scope='SOURCE_BOUND_RETURNED_SUPPORT_ONLY_PREFIX_VS_ALL_FAILED_CONTACTS_NOT_PHYSICAL_PERMISSION',
        source_witnesses=[witness(vehicle,check),witness(vehicle,step),witness(catalog,classify),witness(binding,attach),witness(prior,parent),witness(observer,init)],
        successful_source_contact_classes=['ground_support'],failed_check_appended_contact_frame_may_exist_without_row=True,
        conditional_saved_model_support_contact_upper=69,enabled_robot_subtree_geom_count=26,support_plane_ids=[0],
        actual_ground_contact_future_4_or_8_claimed=False,conditional_collision_type_table_not_actual_binary_semantics=True,
        all_failed_raw_contact_envelope_68900_and_57511936_exception_hold_unchanged=True,
        returned_frame_guard_inside_ALL_exception_observer_implemented_source_checked=True,
        live_guard_or_original_callbacks_executed=0,source_capacity_qualified=False,
        original_capture_Nplus1_sufficient_bounds=bounds,finite_sensor4096_command256_and_serialization_assumptions_qualified=False,
        all60000_storage_impossible_proven=False,normal_codec_changed=False,stop2200_error200_unchanged=True,
        original_Source_NLP_model_physics_replay_scientific_audit_calls=0,formal48_executed=0,mechanism_gain=False,
        source_SHA256={str(p.relative_to(R)):sha(p)for p in sources},input_SHA256={str(p.relative_to(R)):sha(p)for p in [geometry,abi,vehicle,catalog,prior,observer]},
        empty_fixture_directories=[],created_unix=time.time(),
        next='Implement atomic reservation transfer from prospective full closure to actual prefix, source-qualified finite schemas and actual compiled-model/API binding; normal successful bounds do not excuse failed-step loss or enable production. Full external Source/replay/auditor still required.')
    out.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(json.dumps({k:result[k]for k in ['checks_passed','conditional_saved_model_support_contact_upper','original_capture_Nplus1_sufficient_bounds','source_capacity_qualified']}))
if __name__=='__main__':main()
