#!/usr/bin/env python3
"""Run independent cases in separate processes. Never overwrite an earlier run."""
import argparse, collections, concurrent.futures, json, os, subprocess, sys
from pathlib import Path
from simulate import SERIES, ROOT
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('replay','solve'))
    parser.add_argument('batch',nargs='+',help='One or more series names. E.g. N F')
    parser.add_argument('--jobs',type=int,default=1,help='One job per allowed CPU, up to 16')
    parser.add_argument('--out',type=Path,required=True,help='New directory for per-run logs and the check report')
    parser.add_argument('--key',action='append',help='Exact key, repeatable (default: all selected records)')
    args=parser.parse_args()
    cpus=sorted(os.sched_getaffinity(0))
    if not 1<=args.jobs<=min(16,len(cpus)):parser.error('Insufficient allowed CPUs or invalid job count')
    idx=json.loads((ROOT/'records/index.json').read_bytes())
    idx['Z']=json.loads((ROOT/'legacy/Z_index.json').read_bytes())
    groups=list(dict.fromkeys(SERIES.get(g,g) for g in args.batch))
    if any(g not in idx for g in groups):parser.error('Unknown series')
    if args.mode=='solve' and not set(groups)<=set(SERIES.values()):parser.error('Use replay for historical archives')
    tasks=[(g,key)for g in groups for key in sorted(idx[g])if not args.key or key in args.key]
    if args.mode=='solve':
        # Eight original J RP-CCR attempts were technically censored.
        # Retain all attempts for replay, but replan their Jb replacements only.
        tasks=[(g,k)for g,k in tasks if not (g==SERIES['J']and idx[g][k]['status']=='technical_censor')]
    if not tasks or args.key and set(args.key)-{key for _,key in tasks}:parser.error('Unknown case key')
    if args.out.exists():parser.error('Choose a new output directory')
    args.out.mkdir(parents=True)
    def lane(cpu,items):
        report=[]
        for group,key in items:
            archive=idx[group][key]
            name=group+'__'+key+'.log'
            command=['taskset','-c',str(cpu),sys.executable,'-B',str(ROOT/'simulate.py'),args.mode,group,key]
            result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            (args.out/name).write_bytes(result.stdout)
            check=None
            for line in result.stdout.splitlines():
                if line.startswith(b'Original physical arrays match:'):check=b'False' not in line and line.count(b'True')==8
                if line.startswith(b'{"mode": "replay"'):check=all(json.loads(line)['bitwise'].values())
            outcome='error' if result.returncode or check is None else 'match' if check else 'different'
            item=dict(batch=group,key=key,mode=args.mode,reference_status=archive['status'],exit_code=result.returncode,arrays=outcome,log=name)
            print(group,key,outcome,flush=True)
            report.append(item)
        return report
    with concurrent.futures.ThreadPoolExecutor(args.jobs)as pool:
        result=pool.map(lane,cpus[:args.jobs],[tasks[i::args.jobs]for i in range(args.jobs)])
        rows=sorted([row for sub in result for row in sub],key=lambda item:(item['batch'],item['key']))
    (args.out/'checks.json').write_text(json.dumps(rows,indent=2)+'\n')
    print('Array checks:',dict(collections.Counter(t['arrays']for t in rows)))
    if any(t['arrays']=='error' or (t['arrays']=='different'and (t['mode']=='replay'or '_live_' not in t['key'])) for t in rows):return 1
    return 0
if __name__=='__main__':sys.exit(main())
