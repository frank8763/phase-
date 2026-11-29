"""Concurrent production admission probes; no once/model/native step.

Each lane checks the same fresh-source and method prerequisites and writes only
an in-memory result. This is intentionally not an algorithm launch.
"""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

R=Path(__file__).resolve().parents[2]
LANES={'PSF':0,'PCBF':1,'SCCR':2,'PRIEST':3}
SOURCE=R/'runs/manual_four_lane_production'


def probe(item):
    method,cpu=item
    try:
        p=subprocess.run(['taskset','-c',str(cpu),sys.executable,'-B','-c',
            "import json,os,sys; from pathlib import Path; "
            "r=Path(sys.argv[1]); m=sys.argv[2]; "
            "rows={x:(r/x).is_file() for x in ('SOURCE_FREEZE.json','SOURCE_QUALIFICATION.json','REMOTE_READY_RECEIPT.json')}; "
            "print(json.dumps(dict(method=m,cpu=sorted(os.sched_getaffinity(0)),source_files=rows,algorithm_starts=0,formal48=0)))",
            str(SOURCE),method],cwd=R,text=True,capture_output=True,timeout=20)
        if p.returncode:
            return dict(method=method,cpu=cpu,passed=False,error=p.stderr[-1000:],algorithm_starts=0,formal48=0)
        row=json.loads(p.stdout)
        row['passed']=all(row['source_files'].values())
        row['blocker']=None if row['passed'] else 'FRESH_SOURCE_RECOVERY_FILES_MISSING'
        return row
    except BaseException as e:
        return dict(method=method,cpu=cpu,passed=False,error=repr(e),algorithm_starts=0,formal48=0)


def main():
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(probe,LANES.items()))
    result=dict(scope='FOUR_LANE_PRODUCTION_ADMISSION_PROBE',rows=rows,
                source_root=str(SOURCE),algorithm_starts=0,formal48=0,
                model_native_replay_scientific_audit=0,
                once_claims=0,physical_steps=0,
                admitted=False,reason='No fresh source recovery; no algorithm launch')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
