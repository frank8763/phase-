"""Saved-record-only decoder performance experiment; never a production patch.

The proposed traversal only applies to fresh private JSON read trees. It must
not replace the producer roundtrip, whose input is later serialized to disk.
No vehicle, numerical replay, independent vehicle audit or source modification.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import time
import numpy as np

from experiments.manual_four_lane_batch.compact_paths import CompactPaths, TOKEN
from experiments.manual_four_lane_batch.batch_records import Reader

R=Path(__file__).resolve().parents[2]
ACTUAL=R/'runs/manual_dec02_batch_psf/assignments/PSF/batch02_03/actual'
OUT=R/'runs/manual_dec02_resume_diagnosis'


class PrivateReadTree(CompactPaths):
    def _decode(self,value):
        assert self.writer is None, 'READ_ONLY_PROBE_NOT_PRODUCER'
        kind=type(value)
        if kind is dict:
            if len(value)==1 and TOKEN in value:
                return self._resolve(value[TOKEN])
            for key,child in value.items():
                if type(child) in (dict,list):
                    value[key]=self._decode(child)
        elif kind is list:
            for index,child in enumerate(value):
                if type(child) in (dict,list):
                    value[index]=self._decode(child)
        return value


def forbidden(*args,**kwargs):
    raise AssertionError('UNEXPECTED_PHYSICAL_FALLBACK')


def main():
    assert os.sched_getaffinity(0)=={5}
    OUT.mkdir(exist_ok=True)
    output=OUT/'SAVED_DECODER_COMPARISON.json'
    assert not output.exists()
    data=ACTUAL/'BATCH_RECORDS.bin'
    before=data.stat()
    start_digest=sha256(data.read_bytes()).hexdigest()
    expected=json.loads((ACTUAL/'RESULT.json').read_bytes())['batch_records']
    assert start_digest==expected['file_sha256']
    results=[]
    reference={}
    # Same sealed Reader validates the original compression/frame/member chain.
    with data.open('rb') as stream:
        reader=Reader(stream,byte_cap=expected['bytes'])
        assert reader.chain.hex()==expected['chain_sha256']
        for cls in (CompactPaths,PrivateReadTree):
            records=cls(ACTUAL,reader,numpy=np,fallback_json=forbidden,fallback_npz=forbidden,fallback_sha=forbidden)
            total=count=0
            aggregate=sha256()
            started=time.perf_counter()
            for name in sorted(reader.names()):
                if not name.endswith('.json'):
                    continue
                raw=records._raw(ACTUAL/name)
                digest=sha256(raw).hexdigest()
                if cls is CompactPaths:
                    reference[name]=(len(raw),digest)
                else:
                    assert reference[name]==(len(raw),digest),name
                aggregate.update(name.encode()+b'\0'+bytes.fromhex(digest))
                total+=len(raw)
                count+=1
            results.append(dict(implementation=cls.__name__,wall_s=time.perf_counter()-started,
                                json_members=count,restored_bytes=total,ordered_digest=aggregate.hexdigest()))
    after=data.stat()
    assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
    assert sha256(data.read_bytes()).hexdigest()==start_digest
    assert results[0]['ordered_digest']==results[1]['ordered_digest']
    report=dict(saved_record_sha256=start_digest,source=str(ACTUAL.relative_to(R)),
        results=results,all_json_original_bytes_identical=True,
        decoder_speed_ratio=results[0]['wall_s']/results[1]['wall_s'],
        production_code_changed=False,new_models=0,new_vehicle_steps=0,new_numeric_replays=0,
        new_independent_vehicle_audits=0,
        limitation='Decoder-only timing; does not demonstrate full independent audit completes within 1000 seconds; prior technical censor unchanged.')
    with output.open('x') as f:
        json.dump(report,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(report),flush=True)


if __name__=='__main__':main()
