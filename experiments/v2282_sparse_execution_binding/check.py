"""Validate the actual sparse driver's changed call sites and source transforms."""
import ast,hashlib,json,os,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
OLD=R/'experiments/v2271_joined_initializer_recording_driver'
sha=lambda raw:hashlib.sha256(raw).hexdigest()
dump=lambda s:ast.dump(ast.parse(s),include_attributes=False)

def main():
    assert os.sched_getaffinity(0)=={0} and os.environ['PHASE_REPO']==str(R)
    started=time.monotonic();sys.path[:0]=[str(C),str(OLD),str(R)]
    own=sorted(C.glob('*.py'))
    for p in own:compile(p.read_bytes(),str(p),'exec')
    old=(OLD/'driver.py').read_text();new=(C/'driver.py').read_text()
    changes=[("raise RuntimeError('V2235_DORMANT_NO_DRIVER_CONTEXT_SOURCE_OR_PHYSICAL_ADMISSION')",'from assembly import require_driver_entry\nrequire_driver_entry()'),(' from quota import EvidenceQuota\n quota=EvidenceQuota(out,limits);quota.bind_external_names([]);quota.write_enforcement_active=True',' from assembly import make_quota,reserve_independent_audit\n quota=make_quota(out,limits,source);quota.bind_external_names([]);quota.write_enforcement_active=True\n reserve_independent_audit(quota)'),("    physical=load('v1624_qualified_physical_binding',C/'physical_binding.py').physical_binding(out)",'    from assembly import physical_binding\n    physical=physical_binding(out)'),("      auditor=load('v1672_current_component_independent_audit',C/'audit_component.py')\n      result['independent_audit']=attempt('ORIGINAL_COMPONENT_INDEPENDENT_AUDIT',lambda:auditor.audit(task,audit_input,source,predictive_arrays=binding['predictive_arrays']))","      from assembly import independent_audit\n      result['independent_audit']=attempt('ORIGINAL_COMPONENT_INDEPENDENT_AUDIT',lambda:independent_audit(task,audit_input,source,predictive_arrays=binding['predictive_arrays'],quota=quota,save_byte_proof=save))")]
    erased=new
    for before,after in changes:assert erased.count(after)==1;erased=erased.replace(after,before)
    assert dump(erased)==dump(old),'UNDECLARED_DRIVER_BEHAVIOR_CHANGE'
    assert new.index('reserve_independent_audit(quota)')<new.index('gate=RecordingGate(')<new.index('arm(180)')<new.index('physical=physical_binding(out)')
    assert 'from quota import EvidenceQuota'not in new and "C/'physical_binding.py'"not in new and 'lambda:auditor.audit'not in new
    import assembly
    context=assembly.bind_context()
    assert context.C==OLD and context.SOURCE==R/'runs'/C.name and context.ACTIVE_EXEC_GUARD is None
    denials=[]
    for label,call in [('owner',lambda:context.admission({})),('peer',context.native_authority),('driver_entry_CPU0',assembly.require_driver_entry)]:
        try:call()
        except (AssertionError,RuntimeError)as e:denials.append(dict(label=label,error=str(e)))
        else:raise AssertionError('UNQUALIFIED_ENTRY_OPEN:'+label)
    from recipes import derive
    rows,slice_sha=derive()
    assert len(rows)==3
    # Verify the actual resource fallback refers to the published quota alias.
    resources=ast.parse((OLD/'resources.py').read_bytes())
    prepare=next(n for n in resources.body if isinstance(n,ast.FunctionDef)and n.name=='prepare')
    assert any(isinstance(n,ast.ImportFrom)and n.module=='quota'and any(a.name=='base'for a in n.names)for n in ast.walk(prepare))
    assert "base=cls.prepare_grant.__globals__['base']"in (C/'assembly.py').read_text()
    assert "alias.base=base;alias.census=census"in (C/'assembly.py').read_text()
    # Source-selected data are real existing bytes, not padded/generated data.
    scene=assembly.SCENE
    assert (scene/'KNOWN_FIELD.json').is_file()
    assert sha((scene/'KNOWN_FIELD.json').read_bytes())=='a2c27394f18509d828790f7550cb4ab8c11393a4440af7777c0e1a4ce6e9d418'
    assert (scene/'arena.py').read_bytes()==(OLD/'arena.py').read_bytes()
    assert (scene/'SCENE_CASES.json').read_bytes()==(OLD/'SCENE_CASES.json').read_bytes()
    witnesses=[OLD/'driver.py',OLD/'context.py',OLD/'resources.py',OLD/'code_identity.py',OLD/'factory.py',R/'current/runner.py',R/'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json']
    witnesses += [scene/n for n in ['factory.py','scene_binding.py','arena.py','SCENE_CASES.json','KNOWN_FIELD.json']]
    witnesses += [R/'experiments/v2275_exact_cleanup_credit_census'/n for n in ['binding.py','census.py']]
    witnesses += [R/'experiments/v2279_joined_independent_auditor_binding/joined.py']
    assert not any(n in sys.modules for n in ['mujoco','numpy','torch','scipy','jax'])
    print(json.dumps(dict(scope='V2282_SPARSE_DRIVER_ACTUAL_CALLSITE_INTEGRATION',driver_AST_erasure_exact=True,changed_call_sites=4,actual_new_context_refusals=denials,cold_audit_hold_before_first_grant_and_model=True,quota_resource_base_alias_source_checked=True,actual_quota_binding_executed=False,corrected_scene_selected_in_source=True,exact_known_field=True,new_factory_literal_edits_AST_exact=True,actual_three_runner_compilations=rows,factory_literal_slice_AST_SHA256=slice_sha,other8_derived_recipes_not_rebuilt=True,full_original11_runtime_digests_unchanged_by_construction=True,scientific_admission_installed=False,full_runtime_source_qualified=False,whole_initializer_error_capacity_qualified=False,Source_models_native_replay_scientific_audit=0,formal48_executed=0,original120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,PSF_PCBF_source_join_only=True,SCCR_PRIEST_NOT_integrated=True,unknowns=['whole initialization and error/capture capacity','fresh source/recipe/session selection with actual external package and ELF closure','actual replay and independent scientific auditor','SCCR live186/policy and PRIEST orientation-coupled applicability'],source_witnesses=[dict(path=str(p.relative_to(R)),bytes=p.stat().st_size,sha256=sha(p.read_bytes()))for p in witnesses],wall_s=time.monotonic()-started),separators=(',',':')))

if __name__=='__main__':main()
