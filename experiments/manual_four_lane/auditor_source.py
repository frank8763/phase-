"""Original scientific predicates with explicit sensor/console bookkeeping."""
from pathlib import Path

R = Path(__file__).resolve().parents[2]
FILTER = R/'experiments/v2271_joined_initializer_recording_driver'
SCCR = R/'experiments/v2176_sccr_common_plant_component'


def change(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError('EXACT_NEW_AUDITOR_SEAM_CHANGED:'+old[:70].decode())
    return raw.replace(old,new,1)


def filter_auditor():
    raw = (FILTER/'audit_component.py').read_bytes()
    start = raw.index(b" console_path=out/'FILTER_NATIVE_CONSOLE.json'\n")
    end = raw.index(b" closed_path=out/'FILTER_NATIVE_CLOSED.json'\n", start)
    raw = raw[:start]+(
        b" console_path=out/'FILTER_NATIVE_CONSOLE.json'\n"
        b" if console_path.exists():\n"
        b"  from experiments.manual_four_lane.audit_console import audit as audit_console\n"
        b"  console_audit=audit_console(out,read)\n"
    )+raw[end:]
    from experiments.manual_four_lane.audit_console import patch_filter
    raw=patch_filter(raw)
    compile(raw,str(FILTER/'audit_component.py'),'exec',dont_inherit=True)
    return raw


def union_auditor():
    raw = (SCCR/'union_audit.py').read_bytes()
    raw = change(raw,b"METHODS=['RP-CCR'",b"C=R/'experiments/v2176_sccr_common_plant_component'\nMETHODS=['RP-CCR'")
    raw = change(raw,b"record['actor_outputs_used_for_controller_proposal']==(k in [0,5])",
                 b"record['actor_outputs_used_for_controller_proposal']is True ")
    raw = change(raw,b'index=[0,5,10].index(k)',b'index=k//5')
    raw = change(raw,b'  for i,k in enumerate([0,5,10]):',
                 b"  keys=sorted(int(p.stem.rsplit('_',1)[1])for p in out.glob('SCCR_UNION_[0-9][0-9][0-9][0-9][0-9][0-9].json'))\n"
                 b"  assert keys==list(range(0,5*len(keys),5))and len(keys)<=11520,'SCCR_FULL_RECURRENT_SENSOR_PREFIX'\n"
                 b'  for i,k in enumerate(keys):')
    raw = change(raw,b"read(out/f'cycle_{i:06d}_origin.json')",b"read(out/f'cycle_{k:06d}_origin.json')")
    raw = change(raw,b"out/f'SCCR_CP_{i:06d}_PROPOSAL.json'",b"out/f'SCCR_CP_{k:06d}_PROPOSAL.json'")
    raw = change(raw,b"read(out/f'cycle_{i+1:06d}_origin.json')",b"read(out/f'cycle_{k+5:06d}_origin.json')")
    compile(raw,str(SCCR/'union_audit.py'),'exec',dont_inherit=True)
    return raw


def sccr_auditor():
    raw = (SCCR/'audit_component.py').read_bytes()
    raw = change(raw,b"C/'union_audit.py'",b"R/'experiments/v2176_sccr_common_plant_component/union_audit.py'")
    raw = change(raw,
        b" if nav.get('passed'):assert n==2210 and len(normal)==10 and len(all_geometry)==5 and len(stop_covered)==2200 and len(sensor_frames)==3",
        b" if nav.get('passed'):\n"
        b"  assert whole and nav['normal_native']==len(normal)==5*len(sensor_frames)\n"
        b"  assert len(all_geometry)==2*len(sensor_frames)+1 and len(stop_covered)==2200\n"
        b"  assert n==len(normal)+len(stop_covered)\n")
    raw = change(raw,b'whole_navigation_passed=False,component_complete_original_stop=bool(nav.get(\'passed\'))',
                 b'whole_navigation_passed=whole,component_complete_original_stop=whole')
    raw = change(raw,b'explicit_learned_policy_calls=6 if nav.get(\'passed\')else None',
                 b'explicit_learned_policy_calls=2*len(sensor_frames)')
    compile(raw,str(SCCR/'audit_component.py'),'exec',dont_inherit=True)
    return raw


def priest_auditor():
    raw = filter_auditor()
    start = raw.index(b' query_audit=dict(query_records=0,')
    end = raw.index(b' console_path=out/', start)
    raw = raw[:start] + (
        b' from experiments.manual_dec01_remaining.priest_formal_audit import audit_queries\n'
        b" query_audit=audit_queries(np,out,task,source,batch_records,read,load,causal,"
        b"generic['setup']['known'],seen,normal,commands,"
        b"fixed_stop=bool(nav.get('recording_qualification_only')))\n"
    ) + raw[end:]
    raw = change(raw,
        b" if nav.get('passed'):assert whole and nav['normal_native']==len(normal)",
        b" departure=None\n"
        b" if nav.get('departure_qualification'):\n"
        b"  from experiments.manual_dec01_remaining.priest_formal_audit import audit_departure\n"
        b"  departure=audit_departure(np,nav,states,commands,normal,stop_covered,out,read)\n"
        b" if nav.get('passed') and departure is None:assert whole and nav['normal_native']==len(normal)")
    raw = change(raw, b'component_complete_original_stop=whole,actual_native=',
                 b"component_complete_original_stop=whole or bool(departure and departure['passed']),departure_qualification=departure,actual_native=")
    compile(raw,str(FILTER/'audit_component.py'),'exec',dont_inherit=True)
    return raw


def all_bodies(method):
    if method in ('PSF','PCBF','PRIEST'):
        from experiments.manual_four_lane.audit_console import filter_union_body
        audit=priest_auditor() if method=='PRIEST' else filter_auditor()
        return {FILTER/'audit_component.py':audit,SCCR/'union_audit.py':filter_union_body()}
    if method=='SCCR':
        return {SCCR/'audit_component.py':sccr_auditor(),SCCR/'union_audit.py':union_auditor()}
    raise ValueError('UNREGISTERED_SCIENTIFIC_AUDITOR')
