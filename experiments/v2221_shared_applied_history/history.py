"""A committed body-request prefix is not a native virtual-policy action."""
import copy
import hashlib
import json
import math


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def receipt(value):
    assert value['schema']=='DWA_CURRENT_ACQUISITION_V1' and value['packet_acquisitions']==1
    packet=value['packet']
    assert digest(packet)==value['packet_sha256'], 'RECEIPT_SHA'
    k=packet['native_tick']
    assert type(k)is int and k>=0 and k%5==0
    assert type(packet['sim_time'])in(int,float) and math.isfinite(packet['sim_time']) and abs(packet['sim_time']-.01*k)<=1e-8
    assert packet['steering']['native_tick']==k
    assert value['before_monotonic']<=packet['body_measured_at']==packet['sent_at']==packet['steering']['measured_at']<=value['after_monotonic']
    assert value['scan']['native_tick']==k and abs(value['scan']['time']-packet['sim_time'])<=1e-8
    return packet


def request(value):
    assert type(value)is list and len(value)==3 and value[2]is False, 'REQUEST_SCHEMA'
    v,w,_=value
    assert all(type(x)in(int,float) and math.isfinite(x) for x in (v,w)), 'REQUEST_FINITE'
    assert abs(v)<=.1+1e-12 and (abs(w)<=1e-12 if v==0 else abs(w/v)<=1/1.32+1e-12), 'REQUEST_DOMAIN'


class AppliedHistory:
    def __init__(self,*,episode_id,origin_receipt):
        assert type(episode_id)is str and episode_id
        packet=receipt(origin_receipt)
        assert packet['native_tick']==0, 'EPISODE_MUST_BEGIN_AT_ZERO'
        self.episode=episode_id
        self.end_receipt=copy.deepcopy(origin_receipt)
        self.pending=None
        self.last=None
        self.poisoned=False

    def propose(self,*,episode_id,origin_receipt,requests):
        assert not self.poisoned and self.pending is None, 'PENDING_OR_POISONED'
        self.poisoned=True
        assert episode_id==self.episode and origin_receipt==self.end_receipt, 'FOREIGN_OR_STALE_ORIGIN'
        packet=receipt(origin_receipt)
        assert type(requests)is list and len(requests)==5, 'FIVE_REQUESTS_REQUIRED'
        for value in requests: request(value)
        self.pending=dict(origin_native=packet['native_tick'],origin_receipt_sha256=digest(origin_receipt),
                          requests=copy.deepcopy(requests),origin_controller_memory=copy.deepcopy(packet['controller_memory']))
        self.pending['token']=digest(dict(episode_id=episode_id,**self.pending))
        self.poisoned=False
        return self.pending['token']

    def commit(self,*,episode_id,token,applied_rows,end_receipt):
        assert not self.poisoned and self.pending is not None, 'NO_PENDING_OR_POISONED'
        self.poisoned=True
        p=self.pending
        assert episode_id==self.episode and token==p['token'], 'FOREIGN_COMMIT'
        end=receipt(end_receipt)
        assert end['native_tick']==p['origin_native']+5, 'END_NATIVE'
        assert type(applied_rows)is list and len(applied_rows)==5, 'INCOMPLETE_APPLIED_PREFIX'
        for i,row in enumerate(applied_rows):
            assert type(row)is dict and row['before_native']==p['origin_native']+i and type(row['before_native'])is int, 'APPLIED_ORDER'
            assert row['applied']is True and row['request']==p['requests'][i], 'NOT_ACTUALLY_APPLIED_AS_PROPOSED'
            request(row['request'])
        memory=p['origin_controller_memory']
        assert applied_rows[0]['last_ctrl']==memory['last_ctrl'] and applied_rows[0]['integral']==memory['integral'], 'ORIGIN_MEMORY'
        value=dict(schema='SHARED_COMMITTED_BODY_PREFIX_V1',episode_id=self.episode,
                   origin_native=p['origin_native'],end_native=end['native_tick'],token=token,
                   origin_receipt_sha256=p['origin_receipt_sha256'],end_receipt_sha256=digest(end_receipt),
                   applied_prefix_sha256=digest(applied_rows),requests=copy.deepcopy(p['requests']),
                   units='body_m_s_and_rad_s_and_stale_flag',
                   raw_virtual_steer_wheel_action=None,
                   native_SCCR_previous_action_reconstructed=False,
                   controller_actuator_arithmetic_or_physical_safety_verified=False)
        self.last=copy.deepcopy(value)
        self.end_receipt=copy.deepcopy(end_receipt)
        self.pending=None
        self.poisoned=False
        return value

    def previous_body_prefix(self):
        assert not self.poisoned and self.pending is None, 'UNCOMMITTED_OR_POISONED_HISTORY'
        return copy.deepcopy(self.last)
