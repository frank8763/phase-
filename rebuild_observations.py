"""Rebuild the recorded lidar and contact logs and check uncompressed JSON digests.
Simulation only. Optionally save both logs; output paths must be new.
"""
import argparse, gzip, json, hashlib, zipfile
from pathlib import Path
from simulate import Plant, SERIES, read_case, ROOT, mj
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('batch');ap.add_argument('key')
    ap.add_argument('--out',type=Path,help='New directory to hold reconstructed JSON.gz files')
    args=ap.parse_args();group=SERIES.get(args.batch,args.batch)
    if args.out and args.out.exists():ap.error('Output path exists')
    row,_=read_case(group,args.key)
    with zipfile.ZipFile(ROOT/'observation_checks.zip')as z:meta=json.loads(z.read(group+'.json'))[args.key]
    ticks=meta['ticks']
    ticks=set(range(0,row['native_steps']+1,5)if ticks=='every5'else ticks)
    car=Plant(row['setup'],row['initial'],True);contacts=[]
    ground=int(car.m.geom('floor').id)
    wheel_names={'left_front_wheel','right_front_wheel','left_rear_wheel','right_rear_wheel'}
    wheels={i for i,b in enumerate(car.m.geom_bodyid) if car.m.body(int(b)).name in wheel_names}
    def observe(full=True):
        frame=[]
        for c in car.d.contact:
            i,j=int(c.geom1),int(c.geom2)
            if not ((i==ground and j in wheels)or(j==ground and i in wheels)):
                raise RuntimeError(f'Unexpected contact at {car.count}: {(i,j)}')
            frame.append([i,j,'ground_support',float(c.dist)])
        contacts.append(frame)
        if full and car.count in ticks:car.scan()
    observe()
    for n,v,w,stale in row['controls']:
        for _ in range(n):
            car.step(v,w,bool(stale));observe()
    assert car.count==row['native_steps']
    # The source recorded the failing frame separately, before appending a new
    # accepted step or command. Read that observation only for the contact audit.
    if 'interrupted' in meta:
        assert row['status']=='safety_anomaly'
        state=meta['interrupted']
        for k,v in state.items():
            if k=='time':car.d.time=v
            else:getattr(car.d,k)[:]=v
        mj.mj_kinematics(car.m,car.d);mj.mj_collision(car.m,car.d);observe(False)
        print('Included separately stored interruption frame in contacts only.')
    if args.out:args.out.mkdir(parents=True)
    for name,v in [('CONTACTS',contacts),('SENSORS',car.sensor_rows)]:
        raw=json.dumps(v).encode();sha=hashlib.sha256(raw).hexdigest()
        print(name,len(v),sha,'matches',sha==meta[name])
        if sha!=meta[name]:raise RuntimeError('Log mismatch: '+name)
        if args.out:
            with gzip.open(args.out/(name+'.json.gz'),'xb')as f:f.write(raw)
if __name__=='__main__':main()
