"""Real clock-predicate regression and whole-source erasure, zero models."""
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from experiments.manual_four_lane.admission_clock import require_window

R=Path(__file__).resolve().parents[2]
BASELINE='7f89b9b5d774bce59d8ef766d700857b39775aa5'


def original(path):
    return subprocess.check_output(['git','show',BASELINE+':'+str(path.relative_to(R))],cwd=R)


def function(tree,name):
    return next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name==name)


def source_erasure():
    here=Path(__file__).absolute().parent
    result={}
    for name in ('context.py','assembly.py'):
        path=here/name;prior=original(path);after=path.read_bytes()
        old=ast.parse(prior);new=ast.parse(after)
        if name=='context.py':
            binding=function(new,'binding')
            assert [x.arg for x in binding.args.kwonlyargs]==['purpose']
            binding.args.kwonlyargs=[];binding.args.kw_defaults=[]
            imports=[n for n in binding.body if isinstance(n,ast.ImportFrom)and n.module=='experiments.manual_four_lane.admission_clock']
            calls=[n for n in binding.body if isinstance(n,ast.Expr)and isinstance(n.value,ast.Call)and isinstance(n.value.func,ast.Name)and n.value.func.id=='require_window']
            assert len(imports)==len(calls)==1
            assert ast.unparse(calls[0].value)=="require_window(w, purpose=purpose)"
            binding.body=[n for n in binding.body if n is not imports[0]and n is not calls[0]]
            target=next(n for n in binding.body if isinstance(n,ast.If)and any(isinstance(x,ast.Raise)and 'NEW_ONCE_SOURCE_OR_BOUNDED_OWNER_NOT_ADMITTED'in ast.unparse(x)for x in n.body))
            assert isinstance(target.test,ast.BoolOp)and isinstance(target.test.op,ast.Or)
            target.test.values.append(ast.parse('remaining(w)<=1200',mode='eval').body)
            admission=function(new,'admission')
            assert [x.arg for x in admission.args.kwonlyargs]==['purpose']
            admission.args.kwonlyargs=[];admission.args.kw_defaults=[]
            call=next(n.value for n in admission.body if isinstance(n,ast.Assign)and any(isinstance(x,ast.Name)and x.id=='value'for x in n.targets))
            assert ast.unparse(call)=='binding(purpose=purpose)';call.keywords=[]
        else:
            owner=function(new,'require_owner')
            assert [x.arg for x in owner.args.kwonlyargs]==['purpose']
            owner.args.kwonlyargs=[];owner.args.kw_defaults=[]
            call=next(n.value for n in owner.body if isinstance(n,ast.Assign)and isinstance(n.value,ast.Call)and ast.unparse(n.value.func)=='context.admission')
            assert ast.unparse(call)=='context.admission(task, purpose=purpose)';call.keywords=[]
            audit=function(new,'independent_audit')
            call=audit.body[0].value
            assert ast.unparse(call)=="require_owner(task, source, purpose='independent_audit')";call.keywords=[]
        assert ast.dump(old,include_attributes=False)==ast.dump(new,include_attributes=False),'NON_TIME_AUTHORITY_OR_SAFETY_CHANGE'
        result[name]=dict(before_sha256=hashlib.sha256(prior).hexdigest(),after_sha256=hashlib.sha256(after).hexdigest(),
                         whole_module_AST_erasure_exact=True)
    # The actual inherited driver still requires >600 before calling audit;
    # ordinary plant/optimizer/driver entry calls keep the default purpose.
    driver=(R/'experiments/v2282_sparse_execution_binding/driver.py').read_text()
    assert 'if not inside and actual>0 and' in driver and 'remaining(window)>600:'in driver
    return result


def windows():
    boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    cases=[('roomy',1300,1300,True,True),('audit_close',700,700,False,True),
           ('audit_too_late',599,599,False,False),('wall_limits',500,700,False,False),
           ('monotonic_limits',700,500,False,False),('wall_expired',-1,1300,False,False),
           ('mono_expired',1300,-1,False,False)]
    rows=[]
    for name,wall,mono,normal,audit in cases:
        w=dict(boot_id=boot,absolute_deadline_unix=time.time()+wall,hard_stop_monotonic=time.monotonic()+mono)
        for purpose,expected in [('normal',normal),('independent_audit',audit)]:
            before=copy.deepcopy(w)
            try:remaining=require_window(w,purpose=purpose);accepted=True
            except ValueError:remaining=None;accepted=False
            assert accepted==expected,(name,purpose,accepted,expected)
            assert w==before,'ORIGINAL_WINDOW_MUTATED'
            rows.append(dict(case=name,purpose=purpose,accepted=accepted,original_window_unchanged=True))
    for label,update,purpose in [('wrong_boot',dict(boot_id='wrong'),'independent_audit'),
        ('nonfinite_wall',dict(absolute_deadline_unix=float('nan')),'independent_audit'),
        ('nonfinite_mono',dict(hard_stop_monotonic=float('inf')),'normal'),
        ('unknown_role',{},'initializer')]:
        w=dict(boot_id=boot,absolute_deadline_unix=time.time()+1300,hard_stop_monotonic=time.monotonic()+1300);w.update(update)
        try:require_window(w,purpose=purpose)
        except ValueError:rows.append(dict(case=label,purpose=purpose,accepted=False))
        else:raise AssertionError('UNBOUNDED_OR_FOREIGN_TIME_AUTHORITY')
    return rows


def main():
    if os.sched_getaffinity(0)!={0}:raise ValueError('SOFTWARE_CLOCK_REPAIR_CPU0')
    result=dict(scope='INDEPENDENT_AUDIT_CLOSURE_CLOCK_IMPLEMENTATION_REGRESSION_ONLY',
        source=source_erasure(),actual_dual_clock_predicate=windows(),
        old_normal_cutoff_in_700s_audit_interval='WOULD_REFUSE',new_audit_cutoff='ACCEPTS_TIME_PREDICATE_ONLY',
        all_source_once_cpu_lock_qualification_checks_unchanged=True,
        algorithm_starts=0,formal48=0,model_native_replay_scientific_audit=0,Source_qualification_created=False)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
