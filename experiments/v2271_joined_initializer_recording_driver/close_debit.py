"""Quiescent reserved normal close: one actual census, every byte still charged.

No codec or normal grant/TTL changes. This capability is only usable while the
original actual driver is sealed and its combined hold is spent by one writer.
The scope remains IO-only until independently source/vehicle/audit qualified.
"""
import json,os,threading,time
from pathlib import Path
from experiments.v2255_combined_prefix_reservation.combined import KEY
BLOCK=4096
def block(n):return (n+BLOCK-1)//BLOCK*BLOCK

def json_bytes(value,*,indent=None):
    return sum(len(part.encode('utf-8'))for part in json.JSONEncoder(indent=indent,allow_nan=indent is None).iterencode(value))

class QuiescentCloseDebit:
    def __init__(self,quota,controller,vehicle,initial,np,*,deadline):
        assert quota.grant is None and controller.mode=='sealed' and KEY in quota.holds
        assert not quota.spending and quota.expected_external_names==()
        self.quota=quota;self.controller=controller;self.vehicle=vehicle
        self.pid=os.getpid();self.thread=threading.get_ident();self.boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.deadline=deadline;self.entered=False;self.active=False;self.poisoned=False;self.writes=0;self.admits=0
        self.total=quota.holds[KEY];self.remaining=self.total;self.emitted={};self.debited={}
        output=Path(vehicle.out);self.root=output.parent
        rawtrace=sum(np.asarray(value).nbytes for row in vehicle.rows for value in row.values())
        self.caps={}
        if vehicle.rows:self.caps[output/'NATIVE_TRACE.npz']=block(2*rawtrace+65536+8192*8)+12288
        self.caps[output/'BODY_COMMANDS.json']=block(json_bytes(vehicle.commands,indent=2))+12288
        for name,value in [('CONTACTS.json.gz',vehicle.contacts),('SENSORS.json.gz',vehicle.sensor_rows)]:
            self.caps[output/name]=block(2*json_bytes(value)+65536)+12288
        if not controller.canonical_gap:
            raw=sum(v.nbytes for v in initial.values())*(len(vehicle.rows)+1)
            self.caps[output.parent/'FULL_STATE_NPLUS1.npz']=block(2*raw+65536+8192*6)+12288
        assert sum(self.caps.values())<=self.total,'QUIESCENT_EXACT_SERIALIZER_CAPS_EXCEED_HELD_TOTAL'
        for p in self.caps:
            assert p.is_relative_to(quota.output)and not p.exists()and not p.is_symlink()
            assert p.parent.resolve().is_relative_to(quota.output)
    def owner(self):
        assert self.active and not self.poisoned and os.getpid()==self.pid and threading.get_ident()==self.thread
        assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==self.boot and time.monotonic()<self.deadline
        assert self.quota.grant is None and KEY in self.quota.spending
        assert self.controller.mode in {'sealed','saving_capture','saving_Nplus1'}
    def __enter__(self):
        assert not self.entered and not self.active and not self.poisoned,'QUIESCENT_CLOSE_ALREADY_ATTEMPTED'
        self.entered=True
        assert self.quota.grant is None and self.controller.mode=='sealed' and KEY in self.quota.holds
        assert not self.quota.spending and self.quota.expected_external_names==()
        assert os.getpid()==self.pid and threading.get_ident()==self.thread
        assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==self.boot and time.monotonic()<self.deadline
        self.saved_admit=self.quota.admit;self.saved_charge=self.quota.charge_write
        # Full immutable-census and unchanged all-runs/task/holds equations ONCE
        # before any output byte. RO namespace + sole owner forbids other growth.
        self.snapshot=self.saved_admit(0,'QUIESCENT_COMBINED_CLOSE_SNAPSHOT')
        self.active=True;self.quota.admit=self.admit;self.quota.charge_write=self.charge
        return self
    def admit(self,pending,stage):
        self.owner();assert type(pending)is int and pending>=0
        assert stage=='COMPLETE_NPZ:FULL_STATE_NPLUS1.npz','UNREGISTERED_QUIESCENT_ADMISSION'
        p=self.root/'FULL_STATE_NPLUS1.npz';assert p in self.caps
        assert block(pending)<=self.remaining and block(pending)<=self.caps[p]
        self.admits+=1
        return dict(stage=stage,reserved_pending=pending,remaining=self.remaining,quiescent_snapshot=self.snapshot)
    def charge(self,path,size):
        try:
            self.owner();p=Path(path).absolute();assert p in self.caps and not p.is_symlink()
            assert type(size)is int and size>=0
            emitted=self.emitted.get(p,0)+size;needed=block(emitted)+BLOCK
            prior=self.debited.get(p,0);cost=needed-prior
            assert 0<=cost<=self.remaining and needed<=self.caps[p],'QUIESCENT_MONOTONE_RESERVED_BYTES_EXHAUSTED'
            self.emitted[p]=emitted;self.debited[p]=needed;self.remaining-=cost;self.writes+=1
        except BaseException:
            self.poisoned=True
            raise
    def __exit__(self,kind,error,tb):
        self.quota.admit=self.saved_admit;self.quota.charge_write=self.saved_charge;self.active=False
        if kind is not None:self.poisoned=True
        return False
    def summary(self):
        return dict(actual_census_snapshot=self.snapshot,write_interceptions=self.writes,registered_Nplus1_admissions=self.admits,
                    reserved_total=self.total,debited_total=self.total-self.remaining,remaining=self.remaining,
                    file_debits={str(p):v for p,v in self.debited.items()},file_caps={str(p):v for p,v in self.caps.items()},
                    poison=self.poisoned,compression_or_free_space_credit=0,physical_authority=False)
