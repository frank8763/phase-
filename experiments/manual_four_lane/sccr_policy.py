"""Source-only SCCR lifetime adaptation for a fresh full-route owner.

The original actor architecture, weights, arithmetic and episode checks are
preserved. The closed two-prefix fixture's three-inference limit is replaced
by the registered full-route query ceiling. No actor is constructed here.
"""
import ast
import copy
import hashlib
from pathlib import Path
import sys

R=Path(__file__).resolve().parents[2]
SCCR=R/'experiments/v2176_sccr_common_plant_component'
ACTOR=R/'experiments/v2165_sccr_dual_actor_component/actors.py'
MAX_QUERIES=11520


def actor_body():
    tree=ast.parse(ACTOR.read_bytes())
    nodes=[copy.deepcopy(n)for n in tree.body if
           isinstance(n,ast.ClassDef)and n.name=='FrozenActor'or
           isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='SPECS'for t in n.targets)]
    if len(nodes)!=2:raise ValueError('EXACT_ORIGINAL_ACTOR_AND_SPECS_REQUIRED')
    changed=ast.Module(body=nodes,type_ignores=[])
    sites=[]
    for n in ast.walk(changed):
        if (isinstance(n,ast.Compare)and len(n.ops)==1 and isinstance(n.ops[0],ast.Lt)
                and isinstance(n.left,ast.Attribute)and isinstance(n.left.value,ast.Name)
                and n.left.value.id=='self'and n.left.attr=='calls'
                and len(n.comparators)==1 and isinstance(n.comparators[0],ast.Constant)
                and type(n.comparators[0].value)is int and n.comparators[0].value==3):
            sites.append(n)
    if len(sites)!=1:raise ValueError('EXACT_ORIGINAL_THREE_INFERENCE_FIXTURE_LIMIT')
    sites[0].comparators[0].value=MAX_QUERIES
    return (ast.unparse(ast.fix_missing_locations(changed))+'\n').encode()


def policy_body():
    raw=(SCCR/'policy.py').read_bytes()
    old=b"assert task['scope']=='SCCR_CP_SHARED_ROUTE_NONZERO_COMPONENT'and task['maximum_control_native']==10 and os.environ.get('CUDA_VISIBLE_DEVICES')==''"
    new=b"assert task['method']=='SCCR'and task['native_limit']==60000 and task['stop_native']==2200 and os.environ.get('CUDA_VISIBLE_DEVICES')==''"
    if raw.count(old)!=1:raise ValueError('EXACT_POLICY_CLOSED_FIXTURE_TASK_SEAM')
    raw=raw.replace(old,new,1)
    old=b"exec(compile(ast.Module(body=nodes,type_ignores=[]),str(ORIGINAL),'exec'),globals())"
    new=(b'from experiments.manual_four_lane.sccr_policy import actor_body, dependency_sha\n'
         b"exec(compile(actor_body(),str(ORIGINAL),'exec',dont_inherit=True),globals())")
    if raw.count(old)!=1:raise ValueError('EXACT_POLICY_ACTOR_FRAGMENT_SEAM')
    raw=raw.replace(old,new,1)
    for old,new in [(b"assert sha(path)==h,'FROZEN_ACTOR_HOST_DEPENDENCY_CHANGED'",
                     b"assert dependency_sha(path)==h,'FROZEN_ACTOR_HOST_DEPENDENCY_CHANGED'"),
                    (b"and sha(p)==self.pins[str(p)]",b"and dependency_sha(p)==self.pins[str(p)]")]:
        if raw.count(old)!=1:raise ValueError('EXACT_EXTERNAL_POLICY_HASH_SEAM')
        raw=raw.replace(old,new,1)
    compile(raw,str(SCCR/'policy.py'),'exec',dont_inherit=True)
    return raw


def dependency_sha(path):
    """Read only a recovered source or explicitly bound interpreter dependency.

    The general canonical source sha() remains restricted to Phase paths.
    Imported actor libraries require a separately recovered external binding;
    an arbitrary host path can never become an allowed source alias.
    """
    import context
    p=Path(path).absolute()
    if p.is_relative_to(R):return context.sha(p)
    if p.is_symlink()or not p.is_file():raise ValueError('EXACT_POLICY_DEPENDENCY_FILE')
    resolved=p.resolve()
    binding=context.frozen(context.SOURCE/'EXTERNAL_BINDING.json',
                           context.ACTIVE_EXEC_GUARD.source)
    roots=[Path(row['root']).resolve()for row in binding['package_roots']]
    extras={Path(row['path']).resolve():row['sha256']for row in binding['resolved_extra_libraries']}
    if (not resolved.is_relative_to(Path(sys.prefix).resolve())and
            not(resolved in extras and resolved.is_relative_to(Path('/usr/lib').resolve()))):
        raise ValueError('POLICY_DEPENDENCY_OUTSIDE_BOUND_INTERPRETER_OR_SYSTEM_ELF')
    if not any(resolved.is_relative_to(root)for root in roots)and resolved not in extras:
        raise ValueError('POLICY_DEPENDENCY_NOT_IN_RECOVERED_EXTERNAL_BINDING')
    before=p.stat();raw=p.read_bytes();after=p.stat()
    fields=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    if fields(before)!=fields(after):raise ValueError('POLICY_DEPENDENCY_CHANGED_DURING_READ')
    h=hashlib.sha256(raw).hexdigest()
    if resolved in extras and extras[resolved]!=h:raise ValueError('POLICY_EXTERNAL_ELF_CHANGED')
    return h
