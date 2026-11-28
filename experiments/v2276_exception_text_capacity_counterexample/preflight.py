"""Exact same-format byte count before an exceptional metadata write.

This detects oversize; it never certifies a bound for arbitrary future errors.
"""
import json
from experiments.v2233_raw_contact_diagnostics.metadata_bits import encode
from experiments.v2234_contact_writer_join.writer import STATES

def metadata(record):
    states=[k for k in STATES if k in record]
    value={k:v for k,v in record.items()if k not in STATES}
    value['available_state_names']=states
    value['missing_state_names']=[k for k in STATES if k not in states]
    value['record_is_diagnostic_not_physical_continuation_authority']=True
    return value

def exact_size(record):
    encoder=json.JSONEncoder(separators=(',',':'),allow_nan=False)
    return 1+sum(len(chunk.encode())for chunk in encoder.iterencode(encode(metadata(record))))

def require_fits(plan,record):
    size=exact_size(record)
    assert size<=plan.metadata_upper,'COMPLETE_EXCEPTION_METADATA_TOO_WIDE_BEFORE_WRITE:'+str(size)
    return size
