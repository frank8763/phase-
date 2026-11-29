"""Source-pinned affinity predicates for ordinary transitive Python imports.

The real OS getter is never replaced. Only the exact AST forms supported by
lane_source are changed; every other module AST is proven identical there.
This includes legacy imports such as chain_tools -> resource_policy, which
do not pass through context.load(). No model or runtime admission is granted.
"""
import hashlib
import ast
import copy
from pathlib import Path
from experiments.manual_four_lane.lane_source import derive

R=Path(__file__).resolve().parents[2]
RESOURCE='experiments/v1067_causal_replan_brake_reserve/resource_policy.py'


def resource_console(raw):
    """Keep ionice status/command, route its two streams to bounded owner pipes.

    The owner already captures descriptors1/2 with a cold-reserved hard cap.
    No /dev/null whitelist or output-boundary exemption is introduced.
    """
    original=ast.parse(raw);tree=copy.deepcopy(original);sites=[]
    for node in ast.walk(tree):
        if not isinstance(node,ast.Call)or not isinstance(node.func,ast.Attribute):continue
        if not(isinstance(node.func.value,ast.Name)and node.func.value.id=='subprocess'and node.func.attr=='run'):continue
        for kw in node.keywords:
            if kw.arg not in {'stdout','stderr'}:continue
            if not(isinstance(kw.value,ast.Attribute)and isinstance(kw.value.value,ast.Name)
                   and kw.value.value.id=='subprocess'and kw.value.attr=='DEVNULL'):
                raise ValueError('EXACT_RESOURCE_CONSOLE_SEAM_CHANGED')
            sites.append((kw.arg,copy.deepcopy(kw.value)))
            kw.value=ast.copy_location(ast.Constant(1 if kw.arg=='stdout'else 2),kw.value)
    if {k for k,_ in sites}!={'stdout','stderr'}or len(sites)!=2:
        raise ValueError('TWO_EXACT_RESOURCE_CONSOLE_SEAMS_REQUIRED')
    restored=copy.deepcopy(tree);pending=dict(sites)
    for node in ast.walk(restored):
        if isinstance(node,ast.keyword)and node.arg in pending:
            node.value=pending.pop(node.arg)
    if pending or ast.dump(restored,include_attributes=False)!=ast.dump(original,include_attributes=False):
        raise ValueError('RESOURCE_CONSOLE_WHOLE_AST_ERASURE_FAILED')
    return (ast.unparse(ast.fix_missing_locations(tree))+'\n').encode()


def selection(method,files):
    result={};uncompilable=[]
    for name,h in files.items():
        if method=='SCCR'and name!=RESOURCE:continue
        if not name.endswith('.py')or not name.startswith(('experiments/','current/')):continue
        path=R/name
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=h:raise ValueError('IMPORT_SOURCE_CHANGED:'+name)
        if b'sched_getaffinity'not in raw:continue
        try:row=derive(raw,str(path),method)
        except SyntaxError as error:
            # The conservative source universe includes retired entry scripts.
            # They cannot execute as Python and are NOT imported/qualified by
            # this selector. Preserve their exact bytes and report them; an
            # actual attempt to import one still raises its original error.
            uncompilable.append(dict(path=name,sha256=h,line=error.lineno,
                offset=error.offset,error=error.msg,selected_for_execution=False))
            continue
        if name==RESOURCE:result[path]=resource_console(row['raw'])
        elif row['changed']:result[path]=row['raw']
    return result,uncompilable


def bodies(method,files):return selection(method,files)[0]


def uncompilable_inputs(method,files):return selection(method,files)[1]


def descriptors(method,files):
    return [dict(path=str(p.relative_to(R)),origin_sha256=files[str(p.relative_to(R))],
        derived_sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),
        transform_source=('experiments/manual_four_lane/import_sources.py'
            if str(p.relative_to(R))==RESOURCE else 'experiments/manual_four_lane/lane_source.py'))
        for p,raw in sorted(bodies(method,files).items())]
