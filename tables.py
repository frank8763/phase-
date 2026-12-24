"""Build UTF-8 tables for inspection, after the checks in reproduce.sh stats."""
import argparse,csv,json
from pathlib import Path
from check_study import test
p=Path(__file__).resolve().parent
def read(x):return json.loads((p/x).read_bytes())
def write(title,header,rows):
    with (out/title).open('x',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f);writer.writerow(header);writer.writerows(rows)
    print(title,len(rows))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True)
    out=ap.parse_args().out
    if out.exists():ap.error('Supply a new directory')
    out.mkdir(parents=True)
    data=read('report/context/paired_check.json');sens=read('data/sensitivity_summary.json')
    results=[]
    for series in ['N','F','G0','G_complete_layouts','G1','J','J_exclude_first']:
        e=data[series].get('success',data[series])
        results.append([series,'original'if series in ('N','F')else 'supplementary',e['n'],e['first'],e['second'],e['difference_pp'],*e['ci'],e['p'],''])
    for key,group in [('NG32',read('data/summary.json')),('speed',sens['speed']),('frequency',sens['frequency'])]:
        for rule in (['old','new']if key=='speed'else ['new']):
            s=group[rule];b=s['paired']
            results.append([key,rule+'_guard',64,s['full']['strict'],s['shooting']['strict'],b['pp'],*b['ci_pp'],b['p'],sens['holm'][key]if rule=='new'else ''])
    a=read('report/audit/ledger.json')
    for label in ('S','S2'):
        rows={(v['case'],v['arm']):v['strict'] for v in a if v['batch']==label}
        n,m,u,pv=test({k:(rows[k,'full'],rows[k,'shooting'])for k,t in rows if t=='full'})
        results.append([label,'continuous_clock',n,m,u,100*(m-u)/n,'','',pv,''])
    write('paired.csv',['series','analysis','pairs','rpccr_stopped','shooting_stopped','difference_pp','pointwise_95_low_pp','pointwise_95_high_pp','two_sided_layout_p','holm_guard_family_only'],results)
    events=[]
    for label in ('N','F','G','J'):
        for v in read('report/events/'+label+'_events.json')['rows']:
            events.append([label,v['case'],v['arm'],v['status'],v['ticks'],v['forward_handoffs'],*[json.dumps(v[k])for k in ('zero','stoploss','selector')],v['reverse'],v['distance'],v['clearance']])
    write('handover_audited.csv',['batch','case','arm','status','steps','forward_handoffs','empty_ticks','stop_refusal_ticks','selection_refusal_ticks','reverse','final_distance_m','minimum_m'],events)
    w=read('records/index.json')
    write('attempts.csv',['batch','key','status','verified','native_steps','min_saved_trace_m','source_trace_sha256'],[[g,k,v['status'],v['verified'],v['native_steps'],v['minimum_trace_m'],v['trace_file_sha256']]for g,z in w.items()for k,v in z.items()])
    v=read('report/context/cross.json')
    write('historical_platforms.csv',['historical_platform','allocations','reused','platform_native_totals','stopped_totals'],[[k,g.get('n'),g.get('reuse'),json.dumps(g.get('native')),json.dumps(g.get('parked'))]for k,g in v['aggregate'].items()])
