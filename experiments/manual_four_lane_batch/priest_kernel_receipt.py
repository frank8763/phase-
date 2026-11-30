"""Bind the exact archived author and the CPU-only port before claiming a moving request."""
from hashlib import sha256
from pathlib import Path
import json

from experiments.manual_four_lane.priest_projection import digest
from experiments.manual_four_lane_batch.priest_current import build
from experiments.v1487_priest_optimizer_contract.cpu_source import prepare_cpu_source

ROOT = Path(__file__).resolve().parents[2]


def receipt_fields(frozen):
    port = prepare_cpu_source()
    actual = sha256(port['source'].encode()).hexdigest()
    if actual != port['ported_sha256'] or actual != frozen['kernel_source_sha256']:
        raise ValueError('PRIEST_FROZEN_KERNEL_BYTES')
    def pinned(name):
        raw = (ROOT/name).read_bytes()
        if sha256(raw).hexdigest() != frozen['files'][name]:
            raise ValueError('PRIEST_REQUEST_MEMBER_CHANGED:'+name)
        return json.loads(raw)
    port_identity = {key:port[key] for key in ('author_sha256','ported_sha256')}
    bundle = build(pinned(frozen['frame']), pinned(frozen['route'])['selected'], port_identity, frozen['files'])
    request = bundle['author']
    if (digest(bundle) != frozen['request_bundle_sha256'] or request['port_identity'] != port_identity
            or request['request_sha256'] != frozen['request_sha256']
            or request['input_sha256'] != frozen['input_sha256']):
        raise ValueError('PRIEST_OWNER_ACTUAL_REQUEST_OR_PORT_CHANGED')
    return dict(kernel_source_sha256=actual, request_sha256=request['request_sha256'],
                input_sha256=request['input_sha256'])
