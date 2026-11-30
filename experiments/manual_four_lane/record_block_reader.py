"""Independent stdlib parser for the deduplicated physical source record."""

from collections.abc import Sequence
from hashlib import sha256
import math
import os
import struct


def exact(stream,size):
    value = stream.read(size)
    if len(value)!=size:
        raise ValueError('PHYSICAL_RECORD_TRUNCATED')
    return value


def state(data,offset,length,tick):
    result = data[offset:offset+length]
    if len(result)!=length or not all(math.isfinite(x[0]) for x in struct.iter_unpack('<d',result)):
        raise ValueError('PHYSICAL_RECORD_STATE_BITS')
    if abs(struct.unpack_from('<d',result,456)[0]-.01*tick)>1e-8:
        raise ValueError('PHYSICAL_RECORD_STATE_CLOCK')
    return result,offset+length


def contacts(data,offset):
    if offset>=len(data):
        raise ValueError('PHYSICAL_RECORD_MISSING_CONTACT_COUNT')
    count = data[offset]
    end = offset+1+10*count
    if count>69 or end>len(data):
        raise ValueError('PHYSICAL_RECORD_CONTACT_COUNT')
    decoded = []
    for a,b,d in struct.iter_unpack('<BBd',data[offset+1:end]):
        if a>=53 or b>=53 or not math.isfinite(d):
            raise ValueError('PHYSICAL_RECORD_CONTACT_DOMAIN')
        decoded.append([a,b,'ground_support',d])
    return decoded,end


class Reader:
    """Publish the canonical read views only after the complete chain verifies."""

    def __init__(self,path,receipt):
        if not (type(receipt['bytes']) is int and 8<=receipt['bytes']<=79_299_053
                and type(receipt['native']) is int and 0<=receipt['native']<=60000
                and type(receipt['scans']) is int and 0<=receipt['scans']<=12003):
            raise ValueError('PHYSICAL_RECORD_RECEIPT_DOMAIN')
        self.initial = None
        self.rows = []
        self.contacts = []
        self.commands = []
        self.scans = []
        counts = [0,0,0]
        sealed_kind = set()
        chain = bytes(32)
        before = path.lstat()
        if path.is_symlink() or not path.is_file() or before.st_size!=receipt['bytes']:
            raise ValueError('PHYSICAL_RECORD_PATH_OR_LENGTH')
        with path.open('rb') as stream:
            actual = os.fstat(stream.fileno())
            if (before.st_dev,before.st_ino)!=(actual.st_dev,actual.st_ino) or exact(stream,8)!=b'PHREC1\0\0':
                raise ValueError('PHYSICAL_RECORD_MAGIC_OR_INODE')
            while stream.tell()<receipt['bytes']:
                header = exact(stream,11)
                kind,first,count,length = struct.unpack('<BIHI',header)
                if (kind>2 or first!=counts[kind] or kind in sealed_kind
                        or not 1<=count<=128 or (not counts[0] and kind!=0)
                        or (kind==0 and count!=1) or first+count>(1,receipt['native'],receipt['scans'])[kind]
                        or length>count*(1155,1212,546)[kind]
                        or stream.tell()+length+32>receipt['bytes']):
                    raise ValueError('PHYSICAL_RECORD_HEADER')
                data = exact(stream,length)
                chain = sha256(chain+header+data).digest()
                if exact(stream,32)!=chain:
                    raise ValueError('PHYSICAL_RECORD_BLOCK_SHA')
                self._unpack(kind,first,count,data)
                counts[kind] += count
                if count<128:
                    sealed_kind.add(kind)
            if (counts!=[1,receipt['native'],receipt['scans']] or chain.hex()!=receipt['chain_sha256']
                    or stream.read(1)):
                raise ValueError('PHYSICAL_RECORD_FINAL_RECEIPT')
        after = path.lstat()
        identity = lambda st: (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
        if identity(before)!=identity(after):
            raise ValueError('PHYSICAL_RECORD_CHANGED_DURING_READ')
        previous = -1
        zeros = 0
        for row in self.scans:
            tick = row['native_tick']
            if (tick>len(self.rows) or tick%5 or (tick==0 and (zeros>=3 or previous>0))
                    or (tick>0 and tick<=previous)):
                raise ValueError('PHYSICAL_RECORD_SCAN_SEQUENCE')
            zeros += int(tick==0)
            previous = tick

    def _unpack(self,kind,first,count,data):
        offset = 0
        for i in range(first,first+count):
            if kind==0:
                self.initial,offset = state(data,offset,464,0)
            elif kind==1:
                row,offset = state(data,offset,480,i+1)
                if offset+41>len(data):
                    raise ValueError('PHYSICAL_RECORD_COMMAND_WIDTH')
                *command,flag = struct.unpack_from('<5dB',data,offset)
                if flag>1 or not all(math.isfinite(x) for x in command):
                    raise ValueError('PHYSICAL_RECORD_COMMAND_DOMAIN')
                self.rows.append(row)
                self.commands.append([*command,bool(flag)])
                offset += 41
            else:
                if offset+546>len(data):
                    raise ValueError('PHYSICAL_RECORD_SCAN_WIDTH')
                tick,t,x,y,yaw,*values = struct.unpack_from('<H68d',data,offset)
                if not all(math.isfinite(v) for v in (t,x,y,yaw,*values)) or abs(t-.01*tick)>1e-8:
                    raise ValueError('PHYSICAL_RECORD_SCAN_VALUES')
                self.scans.append(dict(native_tick=tick,time=t,xy=[x,y],yaw=yaw,
                                       ranges=values[:32],raw_lidar=values[32:]))
                offset += 546
                continue
            rows,offset = contacts(data,offset)
            self.contacts.append(rows)
        if offset!=len(data):
            raise ValueError('PHYSICAL_RECORD_BLOCK_TRAILING_BYTES')

    def state_fields(self,field,*,full):
        offsets = {'qpos':(0,160),'qvel':(160,312),'ctrl':(312,400),'mocap_pos':(400,424),
                   'mocap_quat':(424,456),'time':(456,464),'clearance':(464,472),'self_margin':(472,480)}
        start,end = offsets[field]
        if full and end>464:
            raise ValueError('NPLUS1_HAS_ONLY_ORIGINAL_FULL_STATE_FIELDS')
        if full:
            yield self.initial[start:end]
        for row in self.rows:
            yield row[start:end]

    def arrays(self,np,*,full):
        shapes = dict(qpos=(20,),qvel=(19,),ctrl=(11,),mocap_pos=(1,3),mocap_quat=(1,4),time=())
        if not full:
            shapes.update(clearance=(),self_margin=())
        count = len(self.rows)+int(full)
        return {name:np.frombuffer(b''.join(self.state_fields(name,full=full)),dtype='<f8').reshape(count,*shape)
                for name,shape in shapes.items()}

    def replay_rows(self,np):
        return ReplayRows(self.arrays(np,full=False))


class ReplayRows(Sequence):
    """The original replay consumes ordered row mappings with read-only arrays."""

    def __init__(self,arrays):
        self.arrays = arrays

    def __len__(self):
        return len(self.arrays['time'])

    def __getitem__(self,index):
        if isinstance(index,slice):
            return [self[i] for i in range(*index.indices(len(self)))]
        if not -len(self)<=index<len(self):
            raise IndexError(index)
        return {key:values[index] for key,values in self.arrays.items()}
