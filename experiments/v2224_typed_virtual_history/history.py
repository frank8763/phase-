"""Virtual-history meanings stay distinct; commit only after applied body rows."""
import copy
import math
from experiments.v2221_shared_applied_history.history import AppliedHistory,digest,request,receipt

UNITS='virtual_steer_rad_and_wheel_rad_s'
RAW='RAW_SCCR_VIRTUAL_BEFORE_DECLARED_PROJECTION'
EQUIVALENT='DECLARED_IDEAL_BODY_TWIST_EQUIVALENT_NOT_NATIVE_ACTION'

def finite_pair(value):
    assert type(value)is list and len(value)==2
    assert all(type(v)in(int,float)and math.isfinite(v)for v in value)

def forward(virtual):
    finite_pair(virtual)
    speed=virtual[1]*.12;curve=math.tan(virtual[0])/.6
    assert math.isfinite(speed)and math.isfinite(curve), 'NONFINITE_FORWARD'
    speed=max(-.1,min(.1,speed));curve=max(-1/1.32,min(1/1.32,curve))
    if abs(speed)<.005:speed=0.
    return [speed,speed*curve,False]

def equivalent(body_request):
    request(body_request);v,w,_=body_request
    if v==0:
        assert w==0
        return [0.,0.]
    assert abs(v)>=.005, 'BODY_BELOW_DECLARED_DEADBAND'
    # Declared new representation, never an inverse of SCCR saturation.
    return [math.atan(.6*w/v),v/.12]

class CommittedVirtualHistory:
    def __init__(self,*,episode_id,origin_receipt,convention):
        assert convention in (RAW,EQUIVALENT)
        self.body=AppliedHistory(episode_id=episode_id,origin_receipt=origin_receipt)
        self.episode=episode_id;self.convention=convention;self.pending=None
        self.previous=[0.,0.];self.commit_record=None;self.poisoned=False

    def propose(self,*,origin_receipt,body_request,raw_virtual=None):
        assert not self.poisoned and self.pending is None, 'PENDING_OR_POISONED'
        self.poisoned=True
        request(body_request)
        if self.convention==RAW:
            finite_pair(raw_virtual);virtual=copy.deepcopy(raw_virtual)
        else:
            assert raw_virtual is None, 'RAW_AND_EQUIVALENT_MEANINGS_MIXED'
            virtual=equivalent(body_request)
        projected=forward(virtual)
        # The original body request is committed unchanged, never clipped or
        # silently replaced by roundoff in the equivalent representation.
        assert projected[2] is body_request[2] and all(abs(a-b)<=1e-12 for a,b in zip(projected[:2],body_request[:2])), 'FORWARD_REQUEST_MISMATCH'
        token=self.body.propose(episode_id=self.episode,origin_receipt=origin_receipt,requests=[copy.deepcopy(body_request)for _ in range(5)])
        self.pending=dict(virtual=virtual,body_request=copy.deepcopy(body_request),token=token,proposal_origin_native=receipt(origin_receipt)['native_tick'])
        self.poisoned=False
        return token

    def commit(self,*,token,applied_rows,end_receipt):
        assert not self.poisoned and self.pending is not None, 'NO_PENDING_OR_POISONED'
        self.poisoned=True
        value=self.body.commit(episode_id=self.episode,token=token,applied_rows=applied_rows,end_receipt=end_receipt)
        self.previous=copy.deepcopy(self.pending['virtual'])
        common_rows=[dict(episode_id=self.episode,before_native=r['before_native'],request=copy.deepcopy(r['request']),applied=r['applied'])for r in applied_rows]
        self.commit_record=dict(episode_id=self.episode,origin_native=value['origin_native'],end_native=value['end_native'],
                                token=token,applied_prefix_sha256=digest(common_rows),full_applied_journal_sha256=value['applied_prefix_sha256'],
                                raw_virtual_action=copy.deepcopy(self.previous),history_convention=self.convention,
                                projected_body_request=copy.deepcopy(self.pending['body_request']),
                                body_commit_sha256=digest(value),runtime_source_authenticity_proven=False,
                                native_SCCR_action_reconstructed=False)
        self.pending=None;self.poisoned=False
        return self.previous_action()

    def previous_action(self):
        assert not self.poisoned and self.pending is None, 'UNCOMMITTED_OR_POISONED'
        return dict(virtual_action=copy.deepcopy(self.previous),units=UNITS,commit=copy.deepcopy(self.commit_record),episode_id=self.episode)
