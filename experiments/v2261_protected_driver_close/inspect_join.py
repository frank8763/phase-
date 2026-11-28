"""One stdlib-only integration and capability lifecycle check, no real writer."""
import ast,contextlib,hashlib,importlib.util,json,os,sys,time,types
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;CP=R/'runs/v2152_weekend_research_program/PROTECTED_DRIVER_CLOSE_CHECKPOINT.json'
def tree(p):return ast.parse(p.read_bytes())
def main():
    assert os.sched_getaffinity(0)=={0}
    status=json.loads(CP.read_bytes());assert status['state']=='PRECHARGED_NOT_STARTED'
    files=sorted(C.glob('*.py'))
    for p in files:compile(p.read_bytes(),str(p),'exec')
    old=R/'experiments/v2257_coupled_capture_driver'
    changed={'context.py','driver.py','driver_binding.py','capture_join.py','close_debit.py','inspect_join.py','deliver.py'}
    unchanged=[]
    for p in files:
        if p.name not in changed:
            assert p.read_bytes()==(old/p.name).read_bytes();unchanged.append(p.name)
    assert isinstance(tree(C/'driver.py').body[1],ast.Raise)
    driver=(C/'driver.py').read_text().replace('v2261_protected_driver_close','v2257_coupled_capture_driver').replace('V2261_','V2257_').replace('close_deadline=time.monotonic()+remaining(window)-5,','')
    assert ast.dump(ast.parse(driver))==ast.dump(tree(old/'driver.py'))
    assert 'PRODUCTION_QUALIFIED=False'in(C/'context.py').read_text()
    spec=importlib.util.spec_from_file_location('V2261_NEW_control_only',C/'close_debit.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    KEY=m.KEY;checks=[]
    class Quota:
        def __init__(self):
            self.grant=None;self.holds={KEY:1000000};self.spending=set();self.expected_external_names=();self.output=R/'runs/v2261_DUMMY_UNCREATED';self.calls=0;self.fail=False
        def admit(self,*a):
            self.calls+=1
            if self.fail:raise OSError('INJECTED_SNAPSHOT_FAULT')
            return {'dummy_census':True}
        def charge_write(self,*a):raise AssertionError('UNEXPECTED_REAL_OUTPUT')
    def fresh():
        q=Quota();c=types.SimpleNamespace(mode='sealed',canonical_gap=True);v=types.SimpleNamespace(out=q.output/'physics',rows=[],commands=[],contacts=[],sensor_rows=[])
        p=m.QuiescentCloseDebit(q,c,v,{},None,deadline=time.monotonic()+60)
        return q,c,v,p
    def refused(fn):
        try:fn()
        except (AssertionError,OSError):return
        raise AssertionError('EXPECTED_REFUSAL_MISSING')
    q,c,v,p=fresh();before=(q.admit,q.charge_write)
    with p:
        q.spending.add(KEY);p.owner();q.spending.remove(KEY)
    assert (q.admit,q.charge_write)==before and q.calls==1
    refused(p.__enter__);assert q.calls==1;checks.append('success_then_reentry_refused_restored')
    for name,mutate in [('grant',lambda q,c,p:setattr(q,'grant',object())),('mode',lambda q,c,p:setattr(c,'mode','normal')),('hold',lambda q,c,p:q.holds.clear()),('spending',lambda q,c,p:q.spending.add('other')),('external',lambda q,c,p:setattr(q,'expected_external_names',('other',))),('deadline',lambda q,c,p:setattr(p,'deadline',0)),('pid',lambda q,c,p:setattr(p,'pid',-1)),('thread',lambda q,c,p:setattr(p,'thread',-1)),('boot',lambda q,c,p:setattr(p,'boot','wrong'))]:
        q,c,v,p=fresh();before=(q.admit,q.charge_write);mutate(q,c,p);refused(p.__enter__);refused(p.__enter__);assert q.calls==0 and (q.admit,q.charge_write)==before;checks.append(name+'_mutated_entry_refused_once')
    q,c,v,p=fresh();q.fail=True;before=(q.admit,q.charge_write);refused(p.__enter__);q.fail=False;refused(p.__enter__);assert q.calls==1 and (q.admit,q.charge_write)==before;checks.append('snapshot_fault_sticky')
    q,c,v,p=fresh();before=(q.admit,q.charge_write)
    try:
        with p:raise OSError('INJECTED_BODY_FAULT')
    except OSError:pass
    assert p.poisoned and (q.admit,q.charge_write)==before;refused(p.__enter__);checks.append('body_fault_restores_no_retry')
    joined=tree(C/'capture_join.py');cls=next(n for n in joined.body if isinstance(n,ast.ClassDef));fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef)and n.name=='finish_all')
    oldtree=tree(R/'experiments/v2260_quiescent_close_filesystem/capture_join.py');ofn=next(n for n in oldtree.body[4].body if isinstance(n,ast.FunctionDef)and n.name=='finish_all') if False else next(n for cl in oldtree.body if isinstance(cl,ast.ClassDef)for n in cl.body if isinstance(n,ast.FunctionDef)and n.name=='finish_all')
    rebuilt=[]
    for n in fn.body:
        if isinstance(n,ast.Assign)and isinstance(n.targets[0],ast.Attribute)and n.targets[0].attr=='close_policy':continue
        if isinstance(n,ast.With)and ast.unparse(n.items[0].context_expr)=='self.close_policy':rebuilt.extend(n.body)
        else:rebuilt.append(n)
    fn.body=rebuilt;assert ast.dump(fn)==ast.dump(ofn);checks.append('V2260_corrected_entire_finish_AST_exact_after_wrapper_erasure')
    text=(C/'capture_join.py').read_text();assert text.index('with self.close_policy:')<text.index('if self.controller.canonical_gap:')
    status.update(state='SOURCE_CONTROL_CHECKED_NOT_QUALIFIED',result=dict(checks_passed=True,compiled_modules=len(files),unchanged_modules=len(unchanged),control_checks=checks,driver_AST_exact_except_namespace_deadline=True,closed_V2260_IO_matrix_NOT_rerun=True,actual_source_model_native_IO_replay_audit=0,formal48_executed=0,physical_authorized=False,created_unix=time.time()))
    raw=json.dumps(status,separators=(',',':')).encode()+b'\n';assert len(raw)<=4096;CP.write_bytes(raw)
    print(json.dumps(status['result']))
if __name__=='__main__':main()
