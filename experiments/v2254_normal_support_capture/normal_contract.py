"""Returned-step invariants are narrower than arbitrary failed-step contacts.

No simulator call, classification recomputation or policy information change.
Pair maxima are conditional on the exact primitive collision API; this module
never claims source/binary semantics or production permission from a type table.
"""
import math
from dataclasses import dataclass

PLANE_MAX={2:1,3:2,5:4,6:4}  # sphere, capsule, cylinder, box, all robot subtree
FIELDS={'time','qpos','qvel','ctrl','mocap_pos','mocap_quat','clearance','self_margin'}

@dataclass(frozen=True)
class Envelope:
    ngeom:int
    support_ids:tuple
    robot_ids:tuple
    successful_contact_upper:int
    raw_state_row:int
    nplus1_row:int
    collision_API_semantics_qualified:bool=False

def from_catalog(model,catalog):
    entries=catalog['geoms'];assert len(entries)==int(model.ngeom)
    assert int(model.nflex)==int(model.npair)==int(model.nplugin)==0
    support=[];robot=[];upper=0
    for gid,row in enumerate(entries):
        assert row['geom_id']==gid and row['geom_type']==int(model.geom_type[gid])
        assert row['contype']==int(model.geom_contype[gid]) and row['conaffinity']==int(model.geom_conaffinity[gid])
        enabled=bool(row['contype'] or row['conaffinity'])
        if enabled and row['category']=='support':
            assert row['geom_type']==0;support.append(gid)
        if enabled and row['category']=='robot':
            assert row['geom_type'] in PLANE_MAX;robot.append(gid)
    assert len(support)==1 and robot
    for gid in robot:
        a=entries[gid];b=entries[support[0]]
        if (a['contype']&b['conaffinity']) or (b['contype']&a['conaffinity']):upper+=PLANE_MAX[a['geom_type']]
    state=8*(1+int(model.nq)+int(model.nv)+int(model.nu)+7*int(model.nmocap))
    return Envelope(int(model.ngeom),tuple(support),tuple(robot),upper,state+16,state)

class ReturnedStepContract:
    def __init__(self,vehicle,envelope):
        self.vehicle=vehicle;self.envelope=envelope
    def verify(self,before_rows):
        v=self.vehicle;e=self.envelope
        assert len(v.rows)==before_rows+1 and v.count==len(v.rows)
        assert len(v.contacts)==len(v.rows)+1
        frame=v.contacts[-1]
        assert len(frame)<=e.successful_contact_upper,'RETURNED_SUPPORT_CONTACT_ENVELOPE'
        for row in frame:
            assert len(row)==4 and row[2]=='ground_support'
            a,b=int(row[0]),int(row[1]);assert (a in e.support_ids and b in e.robot_ids) or (b in e.support_ids and a in e.robot_ids)
            assert math.isfinite(float(row[3]))
        assert set(v.rows[-1])==FIELDS
        assert math.isfinite(float(v.rows[-1]['time']))
        assert math.isfinite(float(v.rows[-1]['clearance'])) and math.isfinite(float(v.rows[-1]['self_margin']))
        assert len(v.commands)==len(v.rows) and len(v.commands[-1])==6
        assert all(math.isfinite(float(x))for x in v.commands[-1][:5])
        return True

def prefix_and_closure_bytes(envelope,native):
    """Conservative same-format old CaptureBudget/NPZ envelope, no codec change.

Sensor upper4096 and command upper256 must be source/schema qualified before
production. Includes a FULL arbitrary appended failed contact frame separately;
three raw before/immediate/final buffers remain in the independent57MiB hold.
This estimates sufficient storage, never a physically reachable lower bound.
"""
    assert type(native)is int and 0<=native<=60000
    e=envelope
    # 2-digit geom IDs, max24-character float and longest allowed string.
    compact_contact_row=2+2+2+len('"ground_support"')+24+3
    contact_frame=2+e.successful_contact_upper*(compact_contact_row+1)+16
    contacts=(native+1)*contact_frame
    commands=native*(256+16)
    sensors=(native//5+2)*(4096+16)
    capture=2*(native*e.raw_state_row+contacts+commands+sensors)+262144
    nplus1=2*((e.nplus1_row*(native+1)+4095)//4096*4096)+65536+6*8192
    # A failed check appends contacts BEFORE its assertion and can leave no row.
    failed_frame=2*(e.ngeom*(e.ngeom-1)//2*50*128+32)
    return dict(native=native,capture=capture,Nplus1=nplus1,arbitrary_failed_appended_frame=failed_frame,
                sufficient_total=capture+nplus1+failed_frame,
                complete_physical_capacity_qualified=False)
