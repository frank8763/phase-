"""Module-local inputs for the unchanged replay and scientific audit bodies."""

import gzip
import json
from pathlib import Path

from experiments.manual_four_lane.record_block_reader import Reader


class ArrayFile(dict):
    @property
    def files(self):
        return list(self)

    def __enter__(self):
        return self

    def __exit__(self,*_):
        return False


class RecordHandle:
    def __init__(self,owner,rows):
        self.owner = owner
        self.rows = rows
        self.active = False

    def __enter__(self):
        self.active = True
        return self

    def __exit__(self,*_):
        self.active = False
        return False


class LocalModule:
    def __init__(self,module,**overrides):
        self.module = module
        vars(self).update(overrides)

    def __getattr__(self,name):
        return getattr(self.module,name)


class RecordAccess:
    def __init__(self,output,path,receipt,np,*,real_json):
        self.output = Path(output)
        if (not self.output.is_absolute() or path.parent!=self.output or path.name!='PHYSICAL_RECORDS.blocks'
                or not callable(real_json)):
            raise ValueError('PHYSICAL_RECORD_ACCESS_SCOPE')
        self.index = Reader(path,receipt)
        self.np = np
        self.real_json = real_json

    def load(self,path,*args,**kwargs):
        p = Path(path)
        if p==self.output/'physics/NATIVE_TRACE.npz':
            full = False
        elif p==self.output/'FULL_STATE_NPLUS1.npz':
            full = True
        else:
            return self.np.load(path,*args,**kwargs)
        if args or (kwargs and kwargs!={'allow_pickle':False}):
            raise ValueError('PHYSICAL_RECORD_ARRAY_ACCESS_OPTIONS')
        return ArrayFile(self.index.arrays(self.np,full=full))

    def open(self,path,mode='rb',*args,**kwargs):
        p = Path(path)
        if p==self.output/'physics/CONTACTS.json.gz':
            rows = self.index.contacts
        elif p==self.output/'physics/SENSORS.json.gz':
            rows = self.index.scans
        else:
            return gzip.open(path,mode,*args,**kwargs)
        if mode!='rt' or args or kwargs:
            raise ValueError('PHYSICAL_RECORD_JSON_ACCESS_OPTIONS')
        return RecordHandle(self,rows)

    def json_load(self,handle,*args,**kwargs):
        if not isinstance(handle,RecordHandle):
            return json.load(handle,*args,**kwargs)
        if handle.owner is not self or not handle.active or args or kwargs:
            raise ValueError('PHYSICAL_RECORD_FOREIGN_JSON_HANDLE')
        return handle.rows

    def read(self,path):
        if Path(path)==self.output/'physics/BODY_COMMANDS.json':
            return self.index.commands
        return self.real_json(path)

    def namespace(self,original):
        return dict(original,np=LocalModule(self.np,load=self.load),gzip=LocalModule(gzip,open=self.open),
                    json=LocalModule(json,load=self.json_load),read=self.read)

    def replay(self,vehicle,original_replay,initial,deadline,out):
        """Restore legacy contact tuples for replay."""
        rows = self.index.replay_rows(self.np)
        contacts = [list(map(tuple, frame)) for frame in self.index.contacts]
        if (len(rows)==0 or vehicle.count!=len(rows) or len(vehicle.rows)!=len(rows)
                or len(vehicle.contacts)!=len(contacts) or Path(out)!=self.output/'physics'):
            raise ValueError('PHYSICAL_REPLAY_RECORD_COUNT_OR_SCOPE')
        for name in ('qpos','qvel','ctrl','mocap_pos','mocap_quat','time'):
            values = self.index.state_fields(name,full=True)
            if (self.np.asarray(initial[name]).tobytes()!=next(values)
                    or self.np.asarray(getattr(vehicle.d,name)).tobytes()!=rows[-1][name].tobytes()):
                raise ValueError('PHYSICAL_REPLAY_RECORD_INITIAL_OR_FINAL_BITS')
        saved = vehicle.rows,vehicle.contacts
        try:
            vehicle.rows,vehicle.contacts = rows,contacts
            return original_replay(vehicle,deadline,out)
        finally:
            vehicle.rows,vehicle.contacts = saved
