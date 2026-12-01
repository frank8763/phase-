"""Exact per-method body records for the future recovered source.

These are executable-code identities, never source qualification evidence.
Unsupported PRIEST cannot obtain an identity record by copying another lane.
"""
import hashlib
from pathlib import Path

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
METHODS=('PSF','PCBF','SCCR','PRIEST')


def physical_bindings(method):
    """Use the identical physical recipe and ELF descriptor for the new lane."""
    if method not in METHODS:
        raise ValueError('REGISTERED_METHOD_REQUIRED')
    return R/'runs/manual_overnight_source_scope/methods'/('SCCR' if method=='PRIEST' else method)


def directory(method):
    if method not in METHODS:raise ValueError('REGISTERED_METHOD_REQUIRED')
    return R/'runs/manual_four_lane_production/methods'/method


def body_binding(method,layout='legacy',native_prediction=False):
    from experiments.manual_four_lane.production_source import descriptor
    fragments=[]
    if method in METHODS:
        from experiments.manual_four_lane.sccr_policy import actor_body,ACTOR
        raw=actor_body()
        fragments.append(dict(role='manual_full_route_frozen_actor',
            filename=str(ACTOR),origin=str(ACTOR.relative_to(R)),
            origin_sha256=hashlib.sha256(ACTOR.read_bytes()).hexdigest(),
            transform_source=str((HERE/'sccr_policy.py').relative_to(R)),
            transform_source_sha256=hashlib.sha256((HERE/'sccr_policy.py').read_bytes()).hexdigest(),
            derived_sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw)))
    return dict(method=method,bodies=descriptor(method,layout,native_prediction),fragments=fragments)


def body_record(context,source):
    import gzip,json
    p=context.SOURCE/'METHOD_BODY_BINDINGS.json.gz'
    if str(p.relative_to(R))not in source:
        return context.frozen(context.METHOD_SOURCE/'MANUAL_BODY_BINDING.json',source)
    b=p.read_bytes()
    if hashlib.sha256(b).hexdigest()!=source[str(p.relative_to(R))]:
        raise ValueError('NEW_METHOD_BODY_BUNDLE_SHA')
    v=json.loads(gzip.decompress(b))
    from experiments.manual_four_lane_batch.production_capacity import REMAINING_METHODS
    expected=({REMAINING_METHODS[context.SOURCE.name]} if context.SOURCE.name in REMAINING_METHODS
              else {'PSF','PCBF','SCCR'})
    if set(v)!=expected:raise ValueError('METHOD_BODY_BUNDLE_SET')
    return v[context.METHOD]


SHARED_PRODUCERS=['experiments/v2176_sccr_common_plant_component/'+n+'.py'
    for n in ('union_sampler','depth','union_features','assemble','policy')]


def verify_shared_frame(frame,source):
    import json,math,struct
    digest=lambda x:hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    c=frame['current'];r=frame['request'];s=c['shared_information'];p=s['measured_packet']
    fields={'schema','native_tick','sim_time','episode_id','origin_packet_sha256','sensor_packet_sha256',
        'complete186_f32_le_hex','measured_packet','causal_scan','public_body_path','whole_goal_xy','physical_authority','producer_sources'}
    if set(s)!=fields or s['schema']!='SOURCE_BOUND_COMPLETE186_FILTER_DELIVERY_V1':
        raise ValueError('SHARED_INFORMATION_SCHEMA_OR_PRIVATE_FIELD')
    raw=bytes.fromhex(s['complete186_f32_le_hex'])
    if len(raw)!=744 or not all(math.isfinite(x)for x in struct.unpack('<186f',raw)):
        raise ValueError('SHARED_INFORMATION_COMPLETE186')
    if s['producer_sources']!={n:source[n]for n in SHARED_PRODUCERS}:
        raise ValueError('SHARED_INFORMATION_UNFROZEN_PRODUCER')
    if (s['physical_authority']is not False or c['method']!=r['method']or c['run_id']!=r['run_id']
        or c['run_id']!=s['episode_id']or c['native']!=r['origin_native']or c['native']!=s['native_tick']
        or c['sim_time']!=r['origin_sim_time']or c['sim_time']!=s['sim_time']
        or digest(p)!=s['origin_packet_sha256']or p['native_tick']!=c['native']or p['sim_time']!=c['sim_time']
        or p['body'][:3]!=c['pose']or digest(s)!=r['shared_information_sha256']or r['input_sha256']!=c['input_sha256']):
        raise ValueError('SHARED_INFORMATION_ORIGIN_OR_BINDING')
    for value,key in ((c,'input_sha256'),(r,'request_sha256')):
        clean=dict(value);h=clean.pop(key)
        if digest(clean)!=h:raise ValueError('SHARED_INFORMATION_FRAME_DIGEST')
    return s
