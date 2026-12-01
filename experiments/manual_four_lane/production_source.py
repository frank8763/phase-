"""Exact-path full driver integration; source generation grants no authority.

No inherited short500 capability is selected. The full joined recording driver
keeps its original response/capture/replay/audit lifetime. Provider dispatch,
original-format online journal and console reservation are explicitly joined.
"""
from pathlib import Path
from functools import lru_cache
from experiments.v2286_applied_journal_reservation.journal import driver_source
from experiments.manual_four_lane.auditor_source import all_bodies
from experiments.manual_four_lane.lane_source import derive
from experiments.manual_four_lane.sccr_source import bodies as sccr_bodies

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
BASE=R/'experiments/v2271_joined_initializer_recording_driver'
SPARSE=R/'experiments/v2282_sparse_execution_binding'
SCCR=R/'experiments/v2176_sccr_common_plant_component'


def replace_once(raw,old,new):
    if raw.count(old)!=1:raise ValueError('PRODUCTION_DRIVER_SEAM_CHANGED:'+old[:80].decode())
    return raw.replace(old,new,1)


def driver():
    raw=driver_source((SPARSE/'driver.py').read_bytes(),'v2286_applied_journal_reservation')
    raw=replace_once(raw,
        b' from experiments.v2286_applied_journal_reservation.journal import AppliedJournal',
        b' from experiments.manual_four_lane.compact_applied_journal import AppliedJournal')
    raw=replace_once(raw,b'.commit(save,actual_sealed=',b'.commit(actual_sealed=')
    raw=replace_once(raw,
        b'from experiments.v2271_joined_initializer_recording_driver.driver_binding import RecordingGate, plan',
        b'from experiments.manual_four_lane.lifecycle import RecordingGate, plan')
    for name in ('require_driver_entry','make_quota,reserve_independent_audit','physical_binding','independent_audit'):
        old=('from assembly import '+name).encode()
        raw=replace_once(raw,old,('from experiments.manual_four_lane.assembly import '+name).encode())
    raw=replace_once(raw,
        b' reserve_independent_audit(quota)\n',
        b' reserve_independent_audit(quota)\n'
        b' from experiments.manual_four_lane.assembly import cold_reservations\n'
        b' cold_reservations(METHOD,quota)\n')
    raw=replace_once(raw,
        b"    navigator=load('v1691_current_DWA_navigation',C/'navigation.py')\n"
        b"    result['navigation']=navigator.run(v,binding,task,source,out,save,quota,refresh)",
        b'    from experiments.manual_four_lane.assembly import run as navigate\n'
        b"    result['navigation']=navigate(v,binding,task,source,out,save,quota,refresh)")
    raw=replace_once(raw,
        b"resources=load('v1639_evidence_stage_resources',C/'resources.py');resources.reserve_terminal(quota)",
        b"resources=load('v1639_evidence_stage_resources',C/'resources.py')\n"
        b' from experiments.v2302_integrated_psf_capability.terminal_budget import reserve_terminal\n'
        b' reserve_terminal(quota)')
    raw=replace_once(raw,b"if v.count%500==0:save('ACTUAL_PROGRESS.json',",
        b"if phase=='normal' and getattr(v,'_chain_phase','')=='FILTER_RECEDING_CURRENT' and v.count%500==0:save('ACTUAL_PROGRESS.json',")
    raw=replace_once(raw,b'      gate.allow_original_replay(counted,actual)',
        b'      from experiments.manual_four_lane.lifecycle import validate\n'
        b'      import context,sys\n'
        b"      validate(sys.modules['numpy'],sys.modules['mujoco'],context.ACTIVE_EXEC_GUARD)\n"
        b'      gate.allow_original_replay(counted,actual)')
    raw=replace_once(raw,
        b"method_identity=METHOD+'_IDEAL_KINEMATIC_PSF_PCBF_SHARED_PP_0P6_SPEED_0P08_ORIGINAL_PHYSICAL_GATE'",
        b"method_identity=METHOD+'_DECLARED_MODULE_UNDER_ORIGINAL_PHYSICAL_GATE'")
    raw=replace_once(raw,
        b'full_fresh_t0_navigation=True,current_interface_component=False,final_stop_executed=True,whole_navigation_passed=True,actual_original_goal_reached=True',
        b"full_fresh_t0_navigation=True,current_interface_component=False,final_stop_executed=True,whole_navigation_passed=result['navigation']['whole_goal_with_original_stop'],actual_original_goal_reached=result['navigation']['actual_original_goal_reached']")

    raw=replace_once(raw,b' with caches.TaskLocalCaches(out),guards.bind_original_guard(out):',b' with caches.TaskLocalCaches(out):')
    raw=replace_once(raw,b"result['parallel_resource_report']=__import__('cpu_policy').report()",
        b"result['parallel_resource_report']=__import__('experiments.v2333_manual_four_cpu.resource_policy',fromlist=['report']).report()")
    compile(raw,str(BASE/'driver.py'),'exec',dont_inherit=True)
    return raw


@lru_cache(maxsize=4)
def bodies(method):
    if method not in ('PSF','PCBF','SCCR','PRIEST'):
        raise ValueError('UNREGISTERED_PRODUCTION_METHOD')
    out={BASE/'driver.py':driver()}
    out.update(all_bodies(method))
    out.update({SCCR/name:raw for name,raw in sccr_bodies(method).items()})
    if method=='SCCR':
        # The common driver's independent-audit dispatcher selects this exact
        # absolute path. Bind the SCCR scientific body there explicitly.
        out[BASE/'audit_component.py']=out[SCCR/'audit_component.py']
    scene=BASE/'scene_binding.py'
    raw=scene.read_bytes()
    raw=replace_once(raw,
        b"C=Path(__file__).resolve().parent;R=C.parents[1];O=R/'runs/v2271_joined_initializer_recording_driver'",
        b"R=Path(__file__).resolve().parents[2];C=R/'experiments/v2280_full_initializer_guard_lifetime';O=R/'runs/manual_four_lane_production'")
    # Constructor and replay each declare this import; route both through
    # the source-pinned context loader, with an exact two-site seam check.
    if raw.count(b' from kernel import load\n')!=2:
        raise ValueError('SCENE_CONSTRUCTOR_AND_REPLAY_LOAD_SITES_CHANGED')
    raw=raw.replace(b' from kernel import load\n',b' from context import load\n')
    out[scene]=raw
    # Only the explicit listed original modules receive affinity-predicate
    # derivations. No basename dispatch and no sched_getaffinity replacement.
    sites=[BASE/'work.py',BASE/'exec_guard.py',
        R/'experiments/v2280_full_initializer_guard_lifetime/factory.py',
        R/'experiments/v2302_integrated_psf_capability/runtime_domain.py',
        R/'experiments/v2302_integrated_psf_capability/native_callbacks.py',
        R/'experiments/v2279_joined_independent_auditor_binding/joined.py']
    for path in sites:
        result=derive(path.read_bytes(),str(path),method)
        if result['changed']:out[path]=result['raw']
    for path,raw in out.items():
        compile(raw,str(path),'exec',dont_inherit=True)
    return out


def select_bodies(method,layout,native_prediction=False):
    if method=='PRIEST' and (layout!='PHREC1_BATCH' or not native_prediction):
        raise ValueError('PRIEST_REQUIRES_COMPLETE_QUALIFIED_NATIVE_RECORD_SOURCE')
    if layout=='legacy':return bodies(method)
    if layout=='PHREC1':
        from experiments.manual_four_lane.packed_driver_source import bodies as packed_bodies
        return packed_bodies(method)
    if layout=='PHREC1_BATCH':
        from experiments.manual_four_lane_batch.source import bodies as batch_bodies
        return batch_bodies(method,native_prediction)
    raise ValueError('UNDECLARED_PHYSICAL_RECORD_LAYOUT')


def descriptor(method,layout='legacy',native_prediction=False):
    """Real complete-module source digests, not executable qualification."""
    import hashlib
    result=[]
    producer='production_source.py'if layout=='legacy'else'packed_driver_source.py'
    if layout=='PHREC1_BATCH':
        producer='../manual_four_lane_batch/source.py'
    for path,raw in sorted(select_bodies(method,layout,native_prediction).items()):
        origin=SCCR/'audit_component.py'if method=='SCCR'and path==BASE/'audit_component.py'else path
        result.append(dict(path=str(path.relative_to(R)),origin=str(origin.relative_to(R)),
            origin_sha256=hashlib.sha256(origin.read_bytes()).hexdigest(),
            derived_sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),
            producer=str((HERE/producer).resolve().relative_to(R))))
    return result

def timer_callback_body(method):
    import ast
    path=R/'experiments/v2302_integrated_psf_capability/native_callbacks.py'
    raw=bodies(method).get(path,path.read_bytes())
    tree=ast.parse(raw);sites=[]
    for n in ast.walk(tree):
        if isinstance(n,ast.Expr)and isinstance(n.value,ast.Call)and isinstance(n.value.func,ast.Name)and n.value.func.id=='require_zero'and ast.unparse(n.value)=='require_zero(words)':
            sites.append(n)
    if len(sites)!=1:raise ValueError('EXACT_DEFAULT_TIMER_CALL_SITE')
    sites[0].value=ast.parse('timer_words(words,mj,guard)',mode='eval').body
    tree.body.insert(0,ast.parse('from experiments.manual_four_lane.lifecycle import timer_words').body[0])
    for n in ast.walk(tree):
        if isinstance(n,ast.keyword)and n.arg=='native_callback_slots_null':
            n.value=ast.Constant(False)
    return(ast.unparse(ast.fix_missing_locations(tree))+'\n').encode()

def install_timer(c,guard,method):
    path=R/'experiments/v2302_integrated_psf_capability/native_callbacks.py'
    raw=timer_callback_body(method)
    guard.add_body('exact_native_default_timer',raw,str(path),path,HERE/'production_source.py')
    old=c.derived
    def selected(p):return raw if Path(p).absolute()==path else old(p)
    c.derived=selected
