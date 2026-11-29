"""Future-only progress metadata guard; control and complete capture unchanged."""
import ast
from experiments.v2302_integrated_psf_capability.callback_entry import derived_driver
OLD=b"if v.count%500==0:save('ACTUAL_PROGRESS.json',"
NEW=b"if phase=='normal' and getattr(v,'_chain_phase','')=='FILTER_RECEDING_CURRENT' and v.count%500==0:save('ACTUAL_PROGRESS.json',"
def changed(raw):
 if raw.count(OLD)!=1:raise ValueError('PROGRESS_SOURCE_SEAM')
 body=raw.replace(OLD,NEW,1)
 before=ast.parse(raw);after=ast.parse(body);found=[]
 for node in ast.walk(after):
  if isinstance(node,ast.If)and node.body and isinstance(node.body[0],ast.Expr):
   call=node.body[0].value
   if isinstance(call,ast.Call)and isinstance(call.func,ast.Name)and call.func.id=='save'and call.args and isinstance(call.args[0],ast.Constant)and call.args[0].value=='ACTUAL_PROGRESS.json':found.append(node)
 if len(found)!=1:raise ValueError('PROGRESS_AST_SITE')
 test=found[0].test
 if not isinstance(test,ast.BoolOp)or not isinstance(test.op,ast.And)or len(test.values)!=3:raise ValueError('PROGRESS_PREDICATE')
 expected=ast.parse("phase=='normal' and getattr(v,'_chain_phase','')=='FILTER_RECEDING_CURRENT' and v.count%500==0",mode='eval').body
 if ast.dump(test,include_attributes=False)!=ast.dump(expected,include_attributes=False):raise ValueError('PROGRESS_PREDICATE_CHANGED')
 found[0].test=test.values[-1]
 if ast.dump(before,include_attributes=False)!=ast.dump(after,include_attributes=False):raise ValueError('PROGRESS_NONPREDICATE_CHANGE')
 compile(body,'/PHASE_FUTURE_DERIVED_DRIVER_NOT_SELECTED','exec',dont_inherit=True)
 return body
def driver_source():return changed(derived_driver())
