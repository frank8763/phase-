"""Bounded fsynced state and exclusive markers; authority belongs to future owner."""
import hashlib
import json
import os
from pathlib import Path
from budget import R,S,partition

P=R/'runs/v2152_weekend_research_program'
FIXTURE=P/'V2203_STATE_FIXTURE'
NEXT={'PREPARED':'SOURCE_READY','SOURCE_READY':'SOURCE_FROZEN',
      'SOURCE_FROZEN':'SOURCE_REMOTE_CLOSED','SOURCE_REMOTE_CLOSED':'RUNTIME_CLAIMED',
      'RUNTIME_CLAIMED':'RUNNING','RUNNING':'RUNTIME_CLOSED',
      'RUNTIME_CLOSED':'REMOTE_CLOSED'}

def encode(value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
    assert len(raw)<=4096,'BOUNDED_STATE4KIB_BEFORE_WRITE'
    return raw

def digest(raw):return hashlib.sha256(raw).hexdigest()

class State:
    def __init__(self,root,*,synthetic=False):
        self.root=Path(root)
        assert self.root== (FIXTURE if synthetic else S)
        assert not self.root.is_symlink() and self.root.is_dir()
        self.synthetic=synthetic
        if not synthetic:raise RuntimeError('PRODUCTION_STATE_OWNER_SOURCE_GATES_NOT_IMPLEMENTED')

    def directory_sync(self):
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)

    def read(self):
        path=self.root/'STATE.json';assert not path.is_symlink() and path.stat().st_size<=4096
        raw=path.read_bytes();value=json.loads(raw)
        assert value['synthetic_only'] is self.synthetic and value['generation']>=0
        return value,digest(raw)

    def exclusive(self,name,value):
        assert name in {'SOURCE_ONCE.json','RUNTIME_ONCE.json','OWNED_CHILD.json'}
        raw=encode(dict(value,synthetic_only=self.synthetic,actual_Source_or_numerical_authority=False))
        partition(self.root)
        assert partition(self.root)['metadata']+4096<=36864
        fd=os.open(self.root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            with os.fdopen(fd,'wb')as out:out.write(raw);out.flush();os.fsync(out.fileno())
        finally:self.directory_sync()
        assert (self.root/name).read_bytes()==raw
        partition(self.root)

    def initialize(self):
        value=dict(generation=0,phase='PREPARED',synthetic_only=self.synthetic,
                   actual_Source_or_numerical_authority=False,first_error=None,
                   secondary_errors=[],facts={},previous_state_sha256=None)
        raw=encode(value);partition(self.root)
        assert partition(self.root)['metadata']+4096<=36864
        fd=os.open(self.root/'STATE.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb')as out:out.write(raw);out.flush();os.fsync(out.fileno())
        self.directory_sync();return self.read()

    def update(self,expected_sha,phase,*,facts=None,error=None):
        old,actual=self.read();assert actual==expected_sha,'STALE_STATE_SNAPSHOT'
        assert old['phase']not in {'FAILED','REMOTE_CLOSED'},'ABSORBING_CLOSED_STATE'
        assert phase=='FAILED' or NEXT.get(old['phase'])==phase,'ILLEGAL_PHASE_TRANSITION'
        if phase=='SOURCE_FROZEN':assert (self.root/'SOURCE_ONCE.json').is_file(),'SOURCE_ONCE_REQUIRED'
        if phase=='RUNTIME_CLAIMED':assert (self.root/'RUNTIME_ONCE.json').is_file(),'RUNTIME_ONCE_REQUIRED'
        if phase=='RUNNING':assert (self.root/'OWNED_CHILD.json').is_file(),'CHILD_IDENTITY_REQUIRED'
        new=dict(old,generation=old['generation']+1,phase=phase,previous_state_sha256=actual)
        new['facts']=dict(old['facts'],**(facts or {}))
        if phase=='FAILED':
            assert type(error)is str and error
            new['first_error']=old['first_error']or error
        raw=encode(new) # Serialize and bound BEFORE creating swap.
        partition(self.root);assert partition(self.root)['metadata']+4096<=36864
        swap=self.root/'STATE.swap'
        fd=os.open(swap,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb')as out:out.write(raw);out.flush();os.fsync(out.fileno())
        assert self.read()[1]==expected_sha,'STATE_CHANGED_DURING_WRITE'
        partition(self.root);os.replace(swap,self.root/'STATE.json');self.directory_sync()
        assert (self.root/'STATE.json').read_bytes()==raw
        return self.read()

    def secondary(self,expected_sha,error):
        old,actual=self.read();assert actual==expected_sha,'STALE_STATE_SNAPSHOT'
        assert old['phase']=='FAILED' and old['first_error'] and len(old['secondary_errors'])<4
        new=dict(old,generation=old['generation']+1,previous_state_sha256=actual,
                 secondary_errors=old['secondary_errors']+[str(error)])
        raw=encode(new);assert partition(self.root)['metadata']+4096<=36864
        swap=self.root/'STATE.swap';fd=os.open(swap,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb')as out:out.write(raw);out.flush();os.fsync(out.fileno())
        assert self.read()[1]==expected_sha
        partition(self.root);os.replace(swap,self.root/'STATE.json');self.directory_sync()
        return self.read()
