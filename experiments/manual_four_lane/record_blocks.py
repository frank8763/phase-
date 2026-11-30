"""Lossless physical record blocks for the new four-lane entry."""

from hashlib import sha256
import math
import os
import struct


MAGIC = b'PHREC1\0\0'
BLOCK_ROWS = 128
MAX_NATIVE = 60000
STOP_NATIVE = 2200
ERROR_NATIVE = 200
GEOMS = 53
NORMAL_CONTACTS = 69
MAX_SCANS = MAX_NATIVE//5+3  # two constructor scans and one accepted live t0
STATE_FIELDS = (('qpos', 20), ('qvel', 19), ('ctrl', 11), ('mocap_pos', 3),
                ('mocap_quat', 4), ('time', 1))
STATE_BYTES = 8*sum(size for _,size in STATE_FIELDS)
TRACE_BYTES = STATE_BYTES+16
HEADER = struct.Struct('<BIHI')  # kind, first sequence, record count, bytes
COMMAND = struct.Struct('<5dB')
CONTACT = struct.Struct('<BBd')  # validated model IDs and exact distance bits
SCAN = struct.Struct('<H68d')   # tick, time, xy, yaw, corrupted and raw readings
KINDS = (0,1,2)
INITIAL_MAX = STATE_BYTES+1+NORMAL_CONTACTS*CONTACT.size
NATIVE_MAX = TRACE_BYTES+COMMAND.size+1+NORMAL_CONTACTS*CONTACT.size
SCAN_KEYS = {'native_tick','time','xy','yaw','ranges','raw_lidar'}


def stream_bound(native=MAX_NATIVE, scans=MAX_SCANS):
    if not (type(native) is int and 0<=native<=MAX_NATIVE and type(scans) is int and 0<=scans<=MAX_SCANS):
        raise ValueError('PHYSICAL_RECORD_BOUND_DOMAIN')
    headers = 1+math.ceil(native/BLOCK_ROWS)+math.ceil(scans/BLOCK_ROWS)
    return len(MAGIC)+headers*(HEADER.size+32)+INITIAL_MAX+native*NATIVE_MAX+scans*SCAN.size


def finite(values):
    if not all(type(value) is float and math.isfinite(value) for value in values):
        raise ValueError('PHYSICAL_RECORD_FLOAT64_DOMAIN')


def contact_rows(rows):
    if type(rows) is not list or len(rows)>NORMAL_CONTACTS:
        raise ValueError('NORMAL_CONTACT_ENVELOPE')
    data = bytearray([len(rows)])
    for a,b,category,distance in rows:
        finite((distance,))
        if (type(a) is not int or type(b) is not int or not 0<=a<GEOMS
                or not 0<=b<GEOMS or category!='ground_support'):
            raise ValueError('NORMAL_CONTACT_CLASS_OR_CATALOG')
        data.extend(CONTACT.pack(a,b,distance))
    return data


class Writer:
    """One bounded file, no compression credit, ordered per-stream counters."""

    def __init__(self,path):
        self.path = path
        self.stream = path.open('xb')
        self.chain = bytes(32)
        self.counts = [0,0,0]
        self.pending = {1:[],2:[]}
        self.bytes = 0
        self.last_scan_tick = -1
        self.initial_scans = 0
        self.poisoned = False
        self.closed = False
        try:
            self._write(MAGIC)
        except BaseException:
            self.stream.close()
            raise

    def _write(self,data):
        self.poisoned = True
        if self.stream.write(data) != len(data):
            raise OSError('PHYSICAL_BLOCK_SHORT_WRITE')
        self.stream.flush()
        self.bytes += len(data)
        self.poisoned = False

    def _block(self,kind,rows):
        payload = b''.join(rows)
        header = HEADER.pack(kind,self.counts[kind]-len(rows),len(rows),len(payload))
        chain = sha256(self.chain+header+payload).digest()
        self._write(header+payload+chain)
        self.chain = chain

    def _active(self):
        if self.closed or self.poisoned:
            raise ValueError('PHYSICAL_WRITER_CLOSED_OR_POISONED')

    def initial(self,state,contacts):
        self._active()
        if self.counts != [0,0,0] or type(state) is not bytes or len(state)!=STATE_BYTES:
            raise ValueError('PHYSICAL_SINGLE_INITIAL_STATE')
        data = state+contact_rows(contacts)
        self.counts[0] = 1
        self._block(0,[data])

    def _pending(self,kind,data):
        self.counts[kind] += 1
        pending = self.pending[kind]
        pending.append(data)
        if len(pending)==BLOCK_ROWS:
            self._block(kind,pending)
            pending.clear()

    def native(self,index,state,command,contacts):
        self._active()
        if (self.counts[0]!=1 or index!=self.counts[1]+1 or not 1<=index<=MAX_NATIVE
                or type(state) is not bytes or len(state)!=TRACE_BYTES
                or len(command)!=6 or type(command[-1]) is not bool):
            raise ValueError('PHYSICAL_NATIVE_SEQUENCE_OR_SCHEMA')
        finite(command[:5])
        self._pending(1,state+COMMAND.pack(*command)+contact_rows(contacts))

    def scan(self,record):
        self._active()
        if set(record)!=SCAN_KEYS or self.counts[0]!=1 or self.counts[2]>=MAX_SCANS:
            raise ValueError('PHYSICAL_SCAN_SCHEMA')
        tick = record['native_tick']
        if (type(tick) is not int or not 0<=tick<=self.counts[1] or tick%5
                or (tick==0 and (self.initial_scans>=3 or self.last_scan_tick>0))
                or (tick>0 and tick<=self.last_scan_tick)):
            raise ValueError('PHYSICAL_SCAN_SEQUENCE')
        xy,ranges,raw = (record[name] for name in ('xy','ranges','raw_lidar'))
        if tuple(map(len,(xy,ranges,raw))) != (2,32,32):
            raise ValueError('PHYSICAL_SCAN_SHAPE')
        values = (record['time'],*xy,record['yaw'],*ranges,*raw)
        finite(values)
        if abs(record['time']-.01*tick)>1e-8:
            raise ValueError('PHYSICAL_SCAN_CLOCK')
        self._pending(2,SCAN.pack(tick,*values))
        self.initial_scans += int(tick==0)
        self.last_scan_tick = tick

    def close(self):
        try:
            self._active()
            if self.counts[0]!=1:
                raise ValueError('PHYSICAL_INITIAL_FRAME_MISSING')
            for kind,pending in self.pending.items():
                if pending:
                    self._block(kind,pending)
                    pending.clear()
            if self.bytes>stream_bound(self.counts[1],self.counts[2]):
                raise ValueError('PHYSICAL_RECORD_BOUND_EXCEEDED')
        finally:
            self.closed = True
            self.stream.close()
        with self.path.open('rb') as stream:
            os.fsync(stream.fileno())
            if os.fstat(stream.fileno()).st_size!=self.bytes:
                raise OSError('PHYSICAL_RECORD_FILE_LENGTH')
        fd = os.open(self.path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return dict(bytes=self.bytes,native=self.counts[1],scans=self.counts[2],chain_sha256=self.chain.hex())
