"""Exact JSON views with immutable route suffixes and periodic snapshot references."""

from hashlib import sha256
import json
from pathlib import Path

from experiments.manual_four_lane_batch.record_access import Records
from experiments.manual_four_lane_batch.wire_records import DepthWireRecords
from experiments.v2271_joined_initializer_recording_driver.metadata_pack import serialized

MAGIC = b'PHJSONREF1\0'
TOKEN = '_phase_exact_saved_value'
CHUNK = 2*1024**2
PERIODIC_VALUES = 2401
PATH_VALUES = 14
REF_PREFIX = 'VALUE_'
REF_SUFFIX = '.ref'


def reference_name(raw):
    return REF_PREFIX+sha256(raw).hexdigest()+REF_SUFFIX


def internal(name):
    middle = name[len(REF_PREFIX):-len(REF_SUFFIX)]
    return (name.startswith(REF_PREFIX) and name.endswith(REF_SUFFIX)
            and len(middle)==64 and all(c in '0123456789abcdef' for c in middle))


class CompactPaths(DepthWireRecords):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.periodic_values = set()
        self.path_values = set()
        self.tails = []
        self.residual_bytes = 0

    def eligible(self, path):
        path = Path(path).absolute()
        return super().eligible(path) or path.parent == self.output and internal(path.name)

    def _stored(self, name):
        if not internal(name):
            raise ValueError('EXACT_VALUE_REFERENCE_NAME')
        raw = (self.writer.read_record(name) if self.writer is not None
               else self.view.read(name))
        if reference_name(raw) != name:
            raise ValueError('EXACT_VALUE_REFERENCE_SHA')
        return raw

    def _put(self, value, kind):
        raw = serialized(value)
        if len(raw)>4*1024**2:
            raise ValueError('ORIGINAL_FOUR_MIB_VALUE_BOUND')
        identity=sha256(raw).hexdigest()
        pool=self.periodic_values if kind=='periodic' else self.path_values
        maximum=PERIODIC_VALUES if kind=='periodic' else PATH_VALUES
        if identity not in pool and len(pool)>=maximum:
            raise ValueError('SOURCE_FINITE_VALUE_COUNT')
        names=[]
        for offset in range(0,len(raw),CHUNK):
            chunk=raw[offset:offset+CHUNK]
            name=reference_name(chunk)
            if name not in self.writer.names:
                self.writer.append(name,chunk)
            elif self._stored(name)!=chunk:
                raise ValueError('EXACT_VALUE_REFERENCE_COLLISION')
            names.append(name)
        pool.add(identity)
        return dict(parts=names,bytes=len(raw),sha256=identity)

    def _suffix(self, points):
        if not isinstance(points,list) or len(points)<2:
            raise ValueError('ORIGINAL_ROUTE_POINTS')
        tail=points[1:]
        first=serialized(tail[0])
        for entry in self.tails:
            for start in entry['starts'].get(first,()):
                if len(entry['points'])-start==len(tail) and entry['points'][start:]==tail:
                    marker=dict(value=entry['value'],start=start,first=points[0])
                    if serialized(self._resolve(dict(suffix=marker)))==serialized(points):
                        return dict(suffix=marker)
        value=self._put(tail,'path')
        starts={}
        for index,point in enumerate(tail):
            starts.setdefault(serialized(point),[]).append(index)
        self.tails.append(dict(points=tail,value=value,starts=starts))
        return dict(suffix=dict(value=value,start=0,first=points[0]))

    def _encode(self, value, key=None):
        if key=='poses' and isinstance(value,list):
            return {TOKEN:self._suffix(value)}
        if key in {'periodic','path_world','public_body_path'} and isinstance(value,(dict,list)):
            kind='periodic' if key=='periodic' else 'path'
            return {TOKEN:dict(whole=self._put(value,kind))}
        if isinstance(value,dict):
            if TOKEN in value:
                raise ValueError('ORIGINAL_JSON_REFERENCE_KEY_COLLISION')
            return {name:self._encode(child,name) for name,child in value.items()}
        if isinstance(value,list):
            return [self._encode(child) for child in value]
        return value

    def _value(self, descriptor):
        names=descriptor['parts']
        if not 0<len(names)<=2:
            raise ValueError('EXACT_VALUE_PART_COUNT')
        raw=b''.join(self._stored(name) for name in names)
        if len(raw)!=descriptor['bytes'] or sha256(raw).hexdigest()!=descriptor['sha256']:
            raise ValueError('EXACT_VALUE_WHOLE_SHA')
        return json.loads(raw)

    def _resolve(self, marker):
        if set(marker)=={'whole'}:
            return self._value(marker['whole'])
        if set(marker)=={'suffix'}:
            suffix=marker['suffix']
            points=self._value(suffix['value'])
            start=suffix['start']
            if type(start) is not int or not 0<=start<len(points):
                raise ValueError('EXACT_ROUTE_SUFFIX_RANGE')
            return [suffix['first']]+points[start:]
        raise ValueError('EXACT_VALUE_REFERENCE_SCHEMA')

    def _decode(self, value):
        if isinstance(value,dict):
            if set(value)=={TOKEN}:
                return self._resolve(value[TOKEN])
            return {name:self._decode(child) for name,child in value.items()}
        if isinstance(value,list):
            return [self._decode(child) for child in value]
        return value

    def write_json(self, path, value):
        name=self._name(path)
        if not name.endswith('.json') or self.writer is None:
            raise ValueError('EXACT_JSON_WRITER_REQUIRED')
        # PHWIRE1 still binds the original complete peer text to its exact input.
        from experiments.manual_four_lane_batch.wire_records import sequence, encode
        if sequence(name) is not None:
            self.writer.flush()
            return self.writer.append(name,encode(name,serialized(value),
                                      lambda member:self._raw(self.output/member)))
        original=serialized(value)
        if len(original)>4*1024**2:
            raise ValueError('ORIGINAL_BATCH_RAW_MEMBER_BOUND')
        encoded=self._encode(json.loads(original))
        if serialized(self._decode(encoded))!=original:
            raise ValueError('EXACT_JSON_PRODUCER_ROUNDTRIP')
        body=MAGIC+serialized(dict(original_sha256=sha256(original).hexdigest(),value=encoded))
        from experiments.manual_four_lane_batch.production_capacity import QUERIES, QUERY_METADATA_BYTES
        if self.residual_bytes+len(body)>QUERIES*QUERY_METADATA_BYTES:
            raise ValueError('COMPLETE_JSON_RESIDUAL_BOUND')
        self.writer.append(name,body)
        self.residual_bytes += len(body)

    def _raw(self, path):
        path=Path(path).absolute()
        if path.name.endswith('.npz'):
            return super()._raw(path)
        from experiments.manual_four_lane_batch.wire_records import decode
        raw=Records._raw(self,path)
        raw=decode(path.name,raw,lambda member:self._raw(self.output/member))
        if not raw.startswith(MAGIC):
            return raw
        envelope=json.loads(raw[len(MAGIC):])
        original=serialized(self._decode(envelope['value']))
        if sha256(original).hexdigest()!=envelope['original_sha256']:
            raise ValueError('EXACT_JSON_ORIGINAL_MEMBER_SHA')
        return original

    def verify_all(self, output):
        report=super().verify_all(output)
        for name in self.view.names():
            if internal(name):
                self._stored(name)
            elif name.endswith('.json'):
                self._raw(self.output/name)
        return dict(report,all_original_json_bytes_independently_restored=True,
                    reference_members=len(self.view.names('VALUE_*.ref')))
