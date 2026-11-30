"""Adopt the original exception sink with exact packed contact side data."""

from dataclasses import replace
import hashlib
import json
import os

from experiments.manual_four_lane import record_failure_contacts as contacts
from experiments.v2233_raw_contact_diagnostics.metadata_bits import decode, encode
from experiments.v2247_planned_exception_channel.channel import plan
from experiments.v2251_cold_recording_adoption.driver_binding import AdoptedSink


def packed_plan():
    old = plan(53,catalog_upper=1048576,error_text_upper=1048576)
    return replace(old,metadata_upper=old.catalog_upper+old.error_text_upper+old.fixed_upper,
                   reservation=contacts.reserved_bytes())


class PackedFailureSink(AdoptedSink):
    def emit(self,record):
        if self.events!=0 or self.poisoned or self.active is not None or self.plan!=packed_plan():
            raise ValueError('PACKED_EXCEPTION_ONE_PREHELD_EVENT')
        metadata,index,raw = contacts.pack(record)
        path = self.output/'EXCEPTION_0_CONTACTS.blocks'
        digest = hashlib.sha256(raw).hexdigest()
        metadata['packed_contacts'] = dict(name=path.name,bytes=len(raw),sha256=digest,index=index)
        with self.protected([path]):
            cap = (len(raw)+4095)//4096*4096+12288
            self.file_caps[path] = self.file_remaining[path] = cap
            with path.open('xb') as stream:
                if stream.write(raw)!=len(raw):
                    raise OSError('PACKED_EXCEPTION_CONTACT_SHORT_WRITE')
                stream.flush()
        with path.open('rb') as stream:
            os.fsync(stream.fileno())
            observed = stream.read(len(raw)+1)
        if observed!=raw:
            raise OSError('PACKED_EXCEPTION_CONTACT_READBACK')
        proof = super().emit(metadata)
        saved = decode(json.loads((self.output/'EXCEPTION_0_RECORD.json').read_bytes()))
        present = saved.pop('packed_contacts')
        if present!=metadata['packed_contacts']:
            raise ValueError('PACKED_EXCEPTION_CONTACT_RECEIPT')
        recovered = contacts.restore(saved,present['index'],observed)
        for key in (*contacts.BUFFERS,'contacts_appended'):
            if (key in record)!=(key in recovered) or (key in record and encode(record[key])!=encode(recovered[key])):
                raise ValueError('PACKED_EXCEPTION_CONTACT_RESTORED_FIELDS')
        proof['file_SHA256'][str(path)] = digest
        proof['all_original_contact_bits_roundtrip'] = True
        return proof
