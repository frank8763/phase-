"""Exact per-method body records for the future recovered source.

These are executable-code identities, never source qualification evidence.
Unsupported PRIEST cannot obtain an identity record by copying another lane.
"""
import hashlib
from pathlib import Path

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
METHODS=('PSF','PCBF','SCCR','PRIEST')


def directory(method):
    if method not in METHODS:raise ValueError('REGISTERED_METHOD_REQUIRED')
    return R/'runs/manual_four_lane_production/methods'/method


def body_binding(method):
    from experiments.manual_four_lane.production_source import descriptor
    fragments=[]
    if method=='SCCR':
        from experiments.manual_four_lane.sccr_policy import actor_body,ACTOR
        raw=actor_body()
        fragments.append(dict(role='manual_full_route_frozen_actor',
            filename=str(ACTOR),origin=str(ACTOR.relative_to(R)),
            origin_sha256=hashlib.sha256(ACTOR.read_bytes()).hexdigest(),
            transform_source=str((HERE/'sccr_policy.py').relative_to(R)),
            transform_source_sha256=hashlib.sha256((HERE/'sccr_policy.py').read_bytes()).hexdigest(),
            derived_sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw)))
    return dict(method=method,bodies=descriptor(method),fragments=fragments)


def body_record(context,source):
    import gzip,json
    p=context.SOURCE/'METHOD_BODY_BINDINGS.json.gz'
    if str(p.relative_to(R))not in source:
        return context.frozen(context.METHOD_SOURCE/'MANUAL_BODY_BINDING.json',source)
    b=p.read_bytes()
    if hashlib.sha256(b).hexdigest()!=source[str(p.relative_to(R))]:
        raise ValueError('NEW_METHOD_BODY_BUNDLE_SHA')
    v=json.loads(gzip.decompress(b))
    if set(v)!={'PSF','PCBF','SCCR'}:raise ValueError('METHOD_BODY_BUNDLE_SET')
    return v[context.METHOD]
