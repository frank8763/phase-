"""Archive measurements on preserved PRIEST inputs and exact storage cleanup receipts."""
from datetime import datetime
import json
from pathlib import Path
import statistics

from experiments.manual_dec01_memory import probe_owner,retire_capacity
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.manual_dec01_remaining.afternoon_peer import read,sha

ROOT=probe_owner.ROOT
R=probe_owner.REPO


def result():
    rows={}
    for mode,count in probe_owner.probe.MODE_COUNTS.items():
        owner=ROOT/mode
        path=owner/'actual/RESULT.json'
        close=read(owner/'COMPLETION.json')
        data=read(path)
        if not (close['passed'] and close['closed'] and close['result_sha256']==sha(path)
                and data['passed'] and data['verified_queries']==count and data['actual_cpu']==[3]
                and data['vehicle_steps']==0 and read(owner/'ONCE.json')['attempts']==1):
            raise ValueError('Saved-input result missing or failed: '+mode)
        samples=data['samples']
        rows[mode]=dict(queries=count,cache_sizes=sorted({s['cem_cache'] for s in samples}),
            rss_growth_kib=data['rss_increase_after_first_kib'],peak_kib=max(s['peak_kib'] for s in samples),
            median_warm_seconds=statistics.median(s['elapsed_s'] for s in samples[1:]),
            result_sha256=sha(path),complete_scientific_output_chain=data['exact_output_chain'])
    return dict(passed=True,original=rows['original'],repair=rows['repair'],
        original_source_release=read(ROOT/'SOURCE_REMOTE_CLOSURE.json')['release_id'],
        snapshot_sha256=sha(ROOT/'PROBE_SOURCE.json'),cgroup_limit_bytes=4*1024**3,
        coverage='All 234 durable common_08 queries, one seed and constructor profile; no vehicle replay.',
        formal_starts=0,vehicle_steps=0,old_technical_censor_preserved=True)


def close():
    report=ROOT/'RESULT.json'
    save(report,enc(result()))
    cleanup=retire_capacity.OUT
    assert read(cleanup/'RESULT.json')['files']==5
    small=[report,ROOT/'PROBE_SOURCE.json',ROOT/'SOURCE_REMOTE_CLOSURE.json',
           *(ROOT/m/'actual/RESULT.json' for m in ('original','repair')),
           cleanup/'RESULT.json',cleanup/'APPROVED_IDENTITIES.json',
           Path(__file__).resolve(),Path(retire_capacity.__file__)]
    members=set(small)
    members.update(p for p in ROOT.rglob('*') if p.is_file())
    members.update(p for p in cleanup.iterdir() if p.is_file())
    opts=dict(root=ROOT.with_name(ROOT.name+'_result_sync'),tag='phase-dec02-priest-memory-result',
              code=[str(p.relative_to(R)) for p in small],members=sorted(str(p.relative_to(R)) for p in members),
              summary=dict(result(),commit_message='Archive PRIEST retained-request memory comparison and storage readback',
                           release_name='PRIEST saved-request memory comparison',release_body='Measured original versus bounded static identity. Includes exact output checks and storage retirement receipts.'))
    try:
        proof=publish_fresh(**opts)
    except RuntimeError:
        if not (opts['root']/'RELEASE_RESPONSE.json').is_file():
            raise
        from experiments.manual_dec01_remaining.recover_publication import run
        proof=run(opts['root'])
    save(ROOT/'RESULT_REMOTE_CLOSURE.json',enc(proof))
    print(json.dumps(dict(result(),release=proof['release_id'])))


if __name__=='__main__':
    close()
