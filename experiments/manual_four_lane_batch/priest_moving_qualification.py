"""One new moving-origin PRIEST author/projection component, never a plant.

Select the first retained measured moving frame, without changing the author
settings or choosing an input based on a solver outcome. The static-start
failure/success scope remains closed. Fresh source recovery and once apply.
"""

from hashlib import sha256
import json
from pathlib import Path
import sys


R = Path(__file__).resolve().parents[2]
ORIGIN = R/'experiments/manual_four_lane/priest_author_qualification.py'
SCOPE = 'PRIEST_ADAPTED_FIRST_RECORDED_MOVING_CEM_AND_PROJECTION_ONLY'


def entry_body():
    raw = ORIGIN.read_bytes()
    # Bind the reused immutable call graph through its selected static-source
    # manifest. This reads the old input; it never repeats that old once.
    old = json.loads((R/'runs/manual_priest_real_static_cem_source/PRIEST_SOURCE.json').read_bytes())
    if sha256(raw).hexdigest() != old['files'][str(ORIGIN.relative_to(R))]:
        raise ValueError('ORIGINAL_PRIEST_WORKER_BYTES_CHANGED')
    def change(before, after):
        nonlocal raw
        if raw.count(before) != 1:
            raise ValueError('EXACT_MOVING_PRIEST_SOURCE_SEAM')
        raw = raw.replace(before,after,1)
    change(b"SCOPE = 'PRIEST_ADAPTED_REAL_STATIC_START_CEM_AND_PROJECTION_ONLY'",
           ('SCOPE = '+repr(SCOPE)).encode())
    change(b'from experiments.manual_four_lane.priest_author import author_call_body, common_static_start',
           b'from experiments.manual_four_lane.priest_author import author_call_body\n'
           b'        from experiments.manual_four_lane_batch.priest_current import build')
    change(b"inputs = common_static_start(json.loads(pinned(frozen['frame'])), json.loads(pinned(frozen['route'])),\n"
           b"                                     {k: port[k] for k in ('author_sha256','ported_sha256')})",
           b"inputs = build(json.loads(pinned(frozen['frame'])), json.loads(pinned(frozen['route']))['selected'],\n"
           b"                       {k: port[k] for k in ('author_sha256','ported_sha256')}, frozen['files'])\n"
           b"        if inputs['current']['fixed_origin_native']!=frozen['first_moving_native']:\n"
           b"            raise ValueError('FIRST_RETAINED_MOVING_ORIGIN_CHANGED')")
    change(b"    check_clock()\n    def pinned(name):",
           b"    from experiments.manual_four_lane_batch.priest_clock import AUTHOR_SECONDS, check_remaining\n"
           b"    if frozen['author_work_budget_s'] != AUTHOR_SECONDS: raise ValueError('FRESH_600S_SOURCE_REQUIRED')\n"
           b"    check_remaining(authority)\n    check_clock()\n    def pinned(name):")
    compile(raw,str(ORIGIN),'exec',dont_inherit=True)
    return raw


if __name__=='__main__':
    source=Path(sys.argv[1]).absolute()
    frozen=json.loads((source/'PRIEST_SOURCE.json').read_bytes())
    raw=entry_body()
    if frozen['scope']!=SCOPE or frozen['entry_body_sha256']!=sha256(raw).hexdigest():
        raise ValueError('FRESH_MOVING_PRIEST_CODE_IDENTITY_REQUIRED')
    exec(compile(raw,str(ORIGIN),'exec',dont_inherit=True),
         dict(__file__=str(ORIGIN),__name__='__main__'))
