"""Two real missed warnings. Failing before the new policy is connected."""
from pathlib import Path
import json
def check(guard):
    D=Path(__file__).resolve().parent
    root=D.parents[1]
    def read(p):return json.loads(p.read_bytes())
    old=root/'runs/q3_clock_l106_audit_b'
    assert read(old/'CLOSE.json')['passed'] and read(old/'READBACK.json')['can_test_whole_guard']
    ev=read(old/'L106_A_live_shooting.json')['extra']
    for phase in ('planning','refresh'):
        rows=ev[phase]['tests']
        for n in ('400','800','1600','2100'):
            v=rows[n];raw=v['tracking'];new=guard(raw)
            assert new['refresh']==(raw['whole_veto'] or raw['refresh']), (phase,n,raw)
            if n=='2100':
                assert v['allow'] and not raw['refresh'] and raw['whole_veto'] and new['refresh']
            if n in ('400','800'):
                assert v['allow'] and not new['refresh']
    for old_flag in (True,False):
        for whole in (True,False):
            r=dict(refresh=old_flag,whole_veto=whole)
            assert guard(r)['refresh']==(old_flag or whole)
    return dict(real_roots=2,prior_physical_steps_reexecuted=0,unit_cases=4,real_cases=8)
if __name__=='__main__':
    from rpccr_whole_track_guard import protect
    print(check(protect))
