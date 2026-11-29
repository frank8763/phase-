"""Source-pinned affinity predicates for ordinary transitive Python imports.

The real OS getter is never replaced. Only the exact AST forms supported by
lane_source are changed; every other module AST is proven identical there.
This includes legacy imports such as chain_tools -> resource_policy, which
do not pass through context.load(). No model or runtime admission is granted.
"""
import hashlib
from pathlib import Path
from experiments.manual_four_lane.lane_source import derive

R=Path(__file__).resolve().parents[2]


def selection(method,files):
    result={};uncompilable=[]
    if method=='SCCR':return result,uncompilable
    for name,h in files.items():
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
        if row['changed']:result[path]=row['raw']
    return result,uncompilable


def bodies(method,files):return selection(method,files)[0]


def uncompilable_inputs(method,files):return selection(method,files)[1]


def descriptors(method,files):
    return [dict(path=str(p.relative_to(R)),origin_sha256=files[str(p.relative_to(R))],
        derived_sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),
        transform_source='experiments/manual_four_lane/lane_source.py')
        for p,raw in sorted(bodies(method,files).items())]
