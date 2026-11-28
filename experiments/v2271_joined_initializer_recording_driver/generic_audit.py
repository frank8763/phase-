"""Exact generic actual prefix auditor; explicit fixed pre-discovery component."""
import ast,copy,gzip,hashlib,sys
from pathlib import Path
from context import SOURCE,R,C,read,load,sha
PARENT=R/'experiments/v1195_eight_gib_timed_refuge/audit_refusal.py'

def generic_ast(source):
 assert source[str(PARENT.relative_to(R))]==sha(PARENT),'ORIGINAL_AUDITOR_SHA'
 fn=next(n for n in ast.parse(PARENT.read_text()).body if isinstance(n,ast.FunctionDef)and n.name=='audit')
 i=next(i for i,n in enumerate(fn.body)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='segments'for t in n.targets))
 assert "DIRECT_SEGMENTS.json"in ast.unparse(fn.body[i])and i>10
 keep=copy.deepcopy(fn.body[:i])
 assert all(ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)for a,b in zip(keep,fn.body[:i]))
 fn.body=keep+ast.parse("return dict(n=n,states=states,trace=trace,commands=commands,journal=journal,maximum_controller_error=maximum,maximum_memory_error=memoryerror,setup=setup,p0=p0,sensors=sensors,contacts=contacts)").body
 return ast.fix_missing_locations(fn),dict(generic_original_statements_preserved=i,original_SHA256=sha(PARENT),generic_AST_SHA256=hashlib.sha256(ast.dump(fn,include_attributes=False).encode()).hexdigest(),removed_only_old_discovery_and_whole_task_scope=True)

