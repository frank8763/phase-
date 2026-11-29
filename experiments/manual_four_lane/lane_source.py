"""Source-pinned translation of legacy CPU2 affinity PREDICATES only.

Actual OS affinity getters remain untouched. No numerical constant outside
an affinity comparison is changed. The source/exec manifest must register
every resulting complete-module code body and this producer before use.
"""
import ast
import copy
import hashlib
from pathlib import Path

LANES={'PSF':0,'PCBF':1,'SCCR':2,'PRIEST':3}


def affinity(node):
    """Recognize the actual getter, with only set/list/sorted/tuple wrappers."""
    if (isinstance(node,ast.Call)and isinstance(node.func,ast.Attribute)
            and isinstance(node.func.value,ast.Name)and node.func.value.id=='os'
            and node.func.attr=='sched_getaffinity'and len(node.args)==1 and not node.keywords):
        return True
    return (isinstance(node,ast.Call)and isinstance(node.func,ast.Name)
            and node.func.id in {'sorted','list','set','tuple'}and len(node.args)==1
            and not node.keywords and affinity(node.args[0]))


def two(node):
    if isinstance(node,ast.Constant)and type(node.value)is int and node.value==2:
        return True
    return (isinstance(node,(ast.Set,ast.List,ast.Tuple))and len(node.elts)==1
            and isinstance(node.elts[0],ast.Constant)and type(node.elts[0].value)is int
            and node.elts[0].value==2)


def value(node,cpu):
    if isinstance(node,ast.Constant):
        return ast.copy_location(ast.Constant(value=cpu),node)
    changed=copy.deepcopy(node)
    changed.elts[0]=ast.copy_location(ast.Constant(value=cpu),node.elts[0])
    return changed


def derive(raw,filename,method):
    if method not in LANES:
        raise ValueError('UNREGISTERED_CPU_LANE')
    cpu=LANES[method]
    original=ast.parse(raw,filename=filename)
    tree=copy.deepcopy(original)
    sites=[]
    for node in ast.walk(tree):
        if not isinstance(node,ast.Compare):continue
        # Chained predicates are deliberately not broadened by this producer.
        if len(node.ops)!=1 or len(node.comparators)!=1:continue
        left,right=node.left,node.comparators[0]
        if isinstance(node.ops[0],(ast.Eq,ast.NotEq)):
            if affinity(left)and two(right):side='right'
            elif two(left)and affinity(right):side='left'
            else:continue
        elif isinstance(node.ops[0],(ast.In,ast.NotIn))and two(left)and affinity(right):
            side='left'
        else:continue
        prior=copy.deepcopy(node)
        if side=='left':node.left=value(left,cpu)
        else:node.comparators[0]=value(right,cpu)
        sites.append((node,prior,side))
    if not sites or cpu==2:
        return dict(raw=raw,changed=False,sites=len(sites),assigned_cpu=cpu,
                    origin_sha256=hashlib.sha256(raw).hexdigest(),filename=filename)
    ast.fix_missing_locations(tree)
    changed=(ast.unparse(tree)+'\n').encode()
    compile(changed,filename,'exec',dont_inherit=True)
    # Erase only the recorded resource predicates and prove whole-module AST
    # equality. This includes every safety/math/clock/source/recording check.
    restored=copy.deepcopy(tree)
    changes=[(n,p,s)for n,p,s in sites]
    restore_sites=[n for n in ast.walk(restored)if isinstance(n,ast.Compare)]
    by_location={(n.lineno,n.col_offset):p for n,p,_ in changes}
    for node in restore_sites:
        key=(node.lineno,node.col_offset)
        if key in by_location:
            old=by_location[key]
            node.left=copy.deepcopy(old.left);node.ops=copy.deepcopy(old.ops)
            node.comparators=copy.deepcopy(old.comparators)
    if ast.dump(restored,include_attributes=False)!=ast.dump(original,include_attributes=False):
        raise ValueError('CPU_ROLE_PREDICATE_ERASURE_FAILED')
    return dict(raw=changed,changed=True,sites=len(sites),assigned_cpu=cpu,
                origin_sha256=hashlib.sha256(raw).hexdigest(),
                derived_sha256=hashlib.sha256(changed).hexdigest(),filename=filename,
                other_module_AST_unchanged=True,actual_affinity_getter_unchanged=True)


def from_file(path,method,source):
    path=Path(path).absolute()
    root=Path(__file__).resolve().parents[2]
    if not path.is_relative_to(root)or path.is_symlink():
        raise ValueError('EXACT_PHASE_SOURCE_PATH_REQUIRED')
    raw=path.read_bytes()
    if source.get(str(path.relative_to(root)))!=hashlib.sha256(raw).hexdigest():
        raise ValueError('AFFINITY_SOURCE_NOT_PINNED')
    return derive(raw,str(path),method)
