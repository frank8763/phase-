"""Prepare original scientific audits with only the archived read paths bound."""

from hashlib import sha256

from experiments.manual_four_lane.auditor_source import SCCR, FILTER, all_bodies, change


def bodies(method):
    original = all_bodies(method)
    path = (SCCR if method=='SCCR' else FILTER)/'audit_component.py'
    raw = original[path]
    raw = change(raw,b'*,predictive_arrays):',b'*,predictive_arrays,records):')
    raw = change(raw,b'space=vars(module).copy()',b'space=records.namespace(vars(module))')
    raw = change(raw,b'np=module.np;q=module.q',b"np=records.namespace(vars(module))['np'];q=module.q")
    compile(raw,str(path),'exec',dont_inherit=True)
    return {**original,path:raw}


def verify_produced_fields(records,receipt,*,actual_native,own_replay_native):
    """Check the separately committed producer hashes via the independent reader."""
    index = records.index
    if (receipt.get('canonical_complete') is not True or len(index.rows)!=actual_native
            or actual_native!=own_replay_native or receipt['native']!=actual_native):
        raise ValueError('PACKED_AUDIT_NATIVE_AND_REPLAY_COUNT')
    full = ('qpos','qvel','ctrl','mocap_pos','mocap_quat','time')
    trace = (*full,'clearance','self_margin')
    before = receipt['initial_field_sha256']
    after = receipt['original_trace_field_sha256']
    if set(before)!=set(full) or set(after)!=set(trace):
        raise ValueError('PACKED_AUDIT_PRODUCER_FIELD_INVENTORY')
    for name in full:
        if sha256(next(index.state_fields(name,full=True))).hexdigest()!=before[name]:
            raise ValueError('PACKED_AUDIT_INDEPENDENT_INITIAL_FIELD:'+name)
    for name in trace:
        h = sha256()
        for raw in index.state_fields(name,full=False):
            h.update(raw)
        if h.hexdigest()!=after[name]:
            raise ValueError('PACKED_AUDIT_INDEPENDENT_TRACE_FIELD:'+name)
    return dict(initial_fields=before,trace_fields=after,native=actual_native,
                independent_fullstate_bytes_verified=True)
