"""New recurrent sensor cadence; original sensor/actor arithmetic unchanged.

Only the closed two-prefix fixture's clock restriction and usage annotation
are generalized. State identity, causal producer, committed previous action,
full 186-vector, original camera extraction and actor weights are retained.
These bodies require new source/exec binding before production selection.
"""
import hashlib
from pathlib import Path

R = Path(__file__).resolve().parents[2]
PARENT = R/'experiments/v2176_sccr_common_plant_component'


def change(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError('SCCR_RECURRENT_SOURCE_SEAM_CHANGED')
    return raw.replace(old, new, 1)


def bodies(method='SCCR'):
    if method not in ('PSF','PCBF','SCCR','PRIEST'):raise ValueError('NO_UNQUALIFIED_SHARED_SENSOR_METHOD')
    union = (PARENT/'union_sampler.py').read_bytes()
    union = change(union, b"METHODS=['RP-CCR'", b"C=R/'experiments/v2176_sccr_common_plant_component'\nMETHODS=['RP-CCR'")
    union = change(union,
        b'assert k in [0,5,10]and k>self.last and',
        b'assert type(k)is int and 0<=k<=57600 and k%5==0 and k>self.last and')
    union = change(union, b'actor_outputs_used_for_controller_proposal=(k in [0,5])',
                   ('actor_outputs_used_for_controller_proposal='+str(method=='SCCR')).encode())
    depth = (PARENT/'depth.py').read_bytes()
    depth = change(depth, b"ORIGINAL=R/'runtime/", b"C=R/'experiments/v2176_sccr_common_plant_component'\nORIGINAL=R/'runtime/")
    depth = change(depth, b"a['scope']=='FILTER_CURRENT_VEHICLE_COMPONENT'",
                   b"a['scope']in {'MANUAL_FOUR_LANE_SCIENTIFIC_RUN','ACTUAL_ZERO_NATIVE_SENSOR_QUALIFICATION'}")
    depth = change(depth,b"a=read(O/'PILOT_ADMISSION.json')",b"from context import admission;a,_,_=admission(read(O/'PILOT_TASK.json'))")
    depth = change(depth, b'assert k in [0,5,10]and k>self.last',
                   b'assert type(k)is int and 0<=k<=57600 and k%5==0 and k>self.last')
    private=(PARENT/'private_snapshot.py').read_bytes()
    if private.count(b"C/'private_snapshot.py'")!=2:
        raise ValueError('EXACT_SCCR_PRIVATE_PRODUCER_PIN_SITES_CHANGED')
    private=private.replace(b"C/'private_snapshot.py'",b'Path(__file__).absolute()')
    from experiments.manual_four_lane.sccr_policy import policy_body
    result = {'union_sampler.py': union, 'depth.py': depth,
              'private_snapshot.py':private, 'policy.py':policy_body(method)}
    from experiments.manual_four_lane.lane_source import derive
    result={n:derive(b,str(PARENT/n),method)['raw']for n,b in result.items()}
    for name, raw in result.items():
        compile(raw, str(PARENT/name), 'exec', dont_inherit=True)
    return result


def receipt():
    result = bodies()
    return dict(source_bodies={n: dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
                               for n,b in result.items()},
                sensor_actor_arithmetic_changed=False, previous_action_commit_checks_retained=True,
                registered_native_cadence=5, maximum_native=57600,
                runtime_admitted=False, scientific_sensor_qualification=False)
