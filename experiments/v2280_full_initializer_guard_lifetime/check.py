"""Source erasure and explicit stdlib callback checks; no original body call."""
import ast,copy,hashlib,json,math,os,sys
from pathlib import Path
from . import factory
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
    assert os.sched_getaffinity(0)=={0}
    parent=R/'experiments/v2271_joined_initializer_recording_driver'
    old=ast.parse((parent/'factory.py').read_bytes());new=ast.parse((C/'factory.py').read_bytes())
    orig=next(n for n in old.body if isinstance(n,ast.FunctionDef)and n.name=='initialize')
    nf=next(n for n in new.body if isinstance(n,ast.FunctionDef)and n.name=='initialize')
    # Three explicit admission checks, then moved setup and one outer finally.
    assert ast.unparse(nf.body[0]).startswith('assert os.sched_getaffinity(0) == {2}')
    assert ast.unparse(nf.body[2])=='source_guard.pinned(Path(__file__))'
    moved=nf.body[3:7];outer=nf.body[7];assert len(nf.body)==8 and isinstance(outer,ast.Try)
    assert ast.unparse(moved[3])=='sys.setprofile(prohibit_bootstrap_integration)'
    assert [ast.unparse(n)for n in outer.finalbody]==['sys.setprofile(previous_profile)']
    assert ast.unparse(outer.body[0])=='import mujoco'
    flat=[ast.unparse(n)for n in outer.body]
    assert any(s.startswith('exec(compile(source,')for s in flat)and 'prepare(context, mujoco)'in flat and flat[-1]=='return (context, native)'
    assert not any(isinstance(n,ast.Call)and ast.unparse(n.func)=='sys.setprofile'for n in ast.walk(ast.Module(body=outer.body,type_ignores=[])))
    restored=copy.deepcopy(nf);parts=[];rest=iter(copy.deepcopy(outer.body))
    oldtry=next(n for n in orig.body if isinstance(n,ast.Try)and n.finalbody)
    for n in orig.body:
        if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id in {'reset_gate','previous_profile'}for t in n.targets):parts.append(copy.deepcopy(moved[0 if any(isinstance(t,ast.Name)and t.id=='reset_gate'for t in n.targets)else 1]))
        elif isinstance(n,ast.FunctionDef)and n.name=='prohibit_bootstrap_integration':
            h=copy.deepcopy(moved[2])
            for x in ast.walk(h):
                if isinstance(x,ast.Raise):assert ast.unparse(x.exc.func)=='BootstrapIntegrationDenied';x.exc.func=ast.Name(id='RuntimeError',ctx=ast.Load())
            parts.append(h)
        elif isinstance(n,ast.Expr)and ast.unparse(n)=='sys.setprofile(prohibit_bootstrap_integration)':parts.append(copy.deepcopy(moved[3]))
        elif n is oldtry:
            h=copy.deepcopy(n);h.body=[next(rest)for _ in n.body];parts.append(h)
        else:parts.append(next(rest))
    assert next(rest,None)is None;restored.body=parts
    assert ast.dump(restored,include_attributes=False)==ast.dump(orig,include_attributes=False)
    known=R/'experiments/v1067_causal_replan_brake_reserve/KNOWN_FIELD.json'
    assert not(parent/'KNOWN_FIELD.json').exists()and(C/'KNOWN_FIELD.json').read_bytes()==known.read_bytes()
    for name in ['arena.py','SCENE_CASES.json']:assert(C/name).read_bytes()==(parent/name).read_bytes()
    scene=(C/'scene_binding.py').read_text();assert "O=R/'runs'/C.name"in scene
    assert not any(isinstance(h,ast.ExceptHandler)and(h.type is None or ast.unparse(h.type)=='BaseException')for h in ast.walk(ast.parse((R/'current/runner.py').read_bytes())))
    # CPU0 must refuse before any numerical module import or profiler change.
    before=sys.getprofile()
    try:factory.initialize(10060001,None,source_guard=None)
    except AssertionError as e:assert str(e)=='INITIALIZER_REQUIRES_CPU2'
    else:raise AssertionError('CPU0_FACTORY_ACCEPTED')
    assert sys.getprofile()is before
    production=copy.deepcopy(moved[2]);module=ast.Module(body=[production],type_ignores=[]);ast.fix_missing_locations(module)
    gate=dict(old_detour_calls=0,bootstrap_integrations=0);scope=dict(reset_gate=gate,BootstrapIntegrationDenied=factory.BootstrapIntegrationDenied)
    exec(compile(module,'<V2280_exact_profile_callback>','exec'),scope);callback=scope['prohibit_bootstrap_integration']
    hit=[]
    def _phase21_v3_build_detour():hit.append('BODY_ENTERED')
    previous=sys.getprofile();escaped=False
    try:
        sys.setprofile(callback)
        try:_phase21_v3_build_detour()
        except Exception:raise AssertionError('FATAL_SIGNAL_SWALLOWED_BY_EXCEPTION')
    except factory.BootstrapIntegrationDenied:escaped=True
    finally:cleared=sys.getprofile()is None;sys.setprofile(previous)
    assert escaped and not hit and gate['old_detour_calls']==1 and cleared
    # One literal substitution permits testing a real C-call alias without
    # importing/calling any MuJoCo API. All other callback AST stays exact.
    unit=copy.deepcopy(production)
    for n in ast.walk(unit):
        if isinstance(n,ast.Tuple)and [x.value for x in n.elts if isinstance(x,ast.Constant)]==['mj_step','mj_step1','mj_step2']:n.elts=[ast.Constant(value='sqrt')]
    module=ast.Module(body=[unit],type_ignores=[]);ast.fix_missing_locations(module)
    exec(compile(module,'<V2280_one_name_literal_C_fixture>','exec'),scope);c_hook=scope['prohibit_bootstrap_integration'];alias=math.sqrt
    previous=sys.getprofile();c_denied=False
    try:
        sys.setprofile(c_hook)
        try:alias(-1.)
        except Exception:raise AssertionError('C_ARGUMENT_VALIDATION_REACHED')
    except factory.BootstrapIntegrationDenied:c_denied=True
    finally:c_cleared=sys.getprofile()is None;sys.setprofile(previous)
    assert c_denied and gate['bootstrap_integrations']==1 and c_cleared
    assert all(n not in sys.modules for n in ['mujoco','numpy'])
    witness=[parent/'factory.py',parent/'scene_binding.py',parent/'arena.py',parent/'SCENE_CASES.json',known,R/'current/runner.py']
    print(json.dumps(dict(scope='V2280_NEW_INITIALIZER_SOURCE_LIFETIME_DATA_REPAIR_AND_STDLIB_CALLBACKS',source_erasure_exact=True,profile_source_scope_before_import_through_arena_proven=True,outer_finally_restores_profile=True,
      old_KNOWN_FIELD_absent=True,new_KNOWN_FIELD_SHA256=sha(known.read_bytes()),new_scene_uses_own_approval_root=True,CPU0_factory_refused_before_numeric_import=True,
      exact_Python_detour_body_not_entered=True,C_builtin_alias_denied_before_argument_validation=True,C_fixture_name_literal_substitution_only=True,profile_error_clears_profiler=True,fatal_BaseException_not_caught_by_examined_runner_Exception_handlers=True,
      actual_MuJoCo_API_tested=False,original_factory_runner_arena_called=False,new_namespace_selected=False,initializer_or_zero_native_full_source_qualified=False,
      limits=['no-swallow/alias/thread/ELF behavior of all actual dependencies still unqualified','future recipe/source-session/new scene selection not qualified','profile error clears hook: only examined fatal unwind path supported, not catch-and-continue'],
      source_witnesses=[dict(path=str(p.relative_to(R)),sha256=sha(p.read_bytes()))for p in witness],Source_model_native_replay_original_auditor_calls=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,new_credit=0,deleted_paths=[]),separators=(',',':')))
if __name__=='__main__':main()
