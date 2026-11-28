"""Exact original-cap stage partition. No model or Source qualification."""
from pathlib import Path

R = Path(__file__).resolve().parents[2]
S = R / 'runs/v2203_full_domain_response'
M = 1048576
META = 36864
SOURCE = 4*M
PAYLOAD = 2*M
IO = 272*M
GLOBAL = 16106127360
OLD = 15231647744
PARALLEL = 1048576
PRIOR_PARALLEL = 684032 + 196608 + 131072
FIXED_META = {'STATE.json', 'SOURCE_ONCE.json', 'RUNTIME_ONCE.json', 'OWNED_CHILD.json', 'REVIEW_HELD.original', 'STATE.swap'}
TRANSPORT = {'SOURCE.part000', 'SOURCE.readback', 'RUNTIME.part000', 'RUNTIME.readback'}

def proposal():
    assert PRIOR_PARALLEL+META == PARALLEL
    assert 3*4096+6*4096 == META
    peak = OLD + 8*M + SOURCE + 512*M + IO + PAYLOAD
    assert peak == 16068411392 and peak <= GLOBAL
    return dict(metadata_cap=META, parallel_committed=PRIOR_PARALLEL+META,
                preparation_cap=SOURCE, payload_cap=PAYLOAD, IO_cap=IO,
                root_cap=512*M, global_peak=peak, global_cap=GLOBAL,
                original_baseline=14873092096, prior_evidence_upper=OLD,
                new_global_credit=0)

def partition(root=S):
    total = dict(metadata=0, preparation=0, payload=0, transport=0)
    if not root.exists(): return total
    for p in [root, *root.rglob('*')]:
        if p.is_symlink(): raise AssertionError('NEW_SCOPE_SYMLINK_REFUSED')
        relative = p.relative_to(root)
        if p.is_dir():
            assert str(relative) in {'.', 'PREPARATION', 'RUNTIME'}, 'UNDECLARED_SCOPE_DIRECTORY'
            total['metadata'] += p.stat().st_blocks*512; continue
        assert p.is_file()
        parts = relative.parts
        if len(parts)==1 and p.name in FIXED_META:
            assert p.stat().st_size <= 4096, 'OWNER_METADATA4KIB'
            group='metadata'
        elif len(parts)==1 and p.name in TRANSPORT: group='transport'
        elif len(parts)==2 and parts[0]=='PREPARATION': group='preparation'
        elif len(parts)==2 and parts[0]=='RUNTIME': group='payload'
        else: raise AssertionError('UNDECLARED_SCOPE_FILE:'+str(relative))
        total[group] += p.stat().st_blocks*512
    assert total['metadata']<=META and total['preparation']<=SOURCE and total['payload']<=PAYLOAD
    assert total['transport']<=IO and sum(total.values())<=512*M
    return total
