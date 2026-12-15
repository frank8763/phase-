"""Verify the author snapshot or export it to a brand-new directory without applying changes."""
from restore import *
from pathlib import PurePosixPath
def inspect(path,output=None):
    with tarfile.open(path,'r:gz') as tar:
        allfiles=tar.getmembers()
        if len(set(e.name for e in allfiles))!=len(allfiles) or not all(e.isfile() for e in allfiles):raise ValueError('Invalid member types')
        cat=tar.extractfile('CATALOG.json').read()
        j=json.loads(cat)
        if j['base_commit']!=read('ASSETS.json')['draft']['target_commitish']:raise ValueError('Wrong base')
        entries={e[0]:e for e in j['entries'] if e[1]=='file'}
        if len(entries)+1!=len(allfiles):raise ValueError('Catalog length mismatch')
        if output:output.mkdir(exist_ok=False)
        for p,row in entries.items():
            f=PurePosixPath(p)
            if f.is_absolute() or '..' in f.parts or '.git' in f.parts or not f.parts or str(f)!=p:raise ValueError(p)
            data=tar.extractfile('files/'+p).read()
            if len(data)!=row[2] or hashlib.sha256(data).hexdigest()!=row[3]:raise ValueError(p)
            if output:
                target=output/'files'/p;target.parent.mkdir(exist_ok=True,parents=True)
                with target.open('xb') as dest:dest.write(data)
                target.chmod(row[4]&0o777)
        if output:(output/'CATALOG.json').write_bytes(cat)
        print('base',j['base_commit'],'verified',len(entries),'metadata only',len(j['entries'])-len(entries),'export',output)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['verify','export']);args=parser.parse_args()
    asset=next(a for a in read('ASSETS.json')['assets'] if a['name']=='author-delta-20261215.tar.gz')
    safe('runs').mkdir(exist_ok=True)
    target=safe('runs/phase-author-export-20261215') if args.action=='export' else None
    if target and target.exists():parser.error('Export directory already exists')
    with tempfile.TemporaryDirectory(dir='runs',prefix='.author-') as work:
        path=Path(work)/'author'
        stream([cli,'api',repo+'/releases/assets/'+str(int(asset['asset_id'])),'-H','Accept: application/octet-stream'],path,asset['bytes'],asset['sha256'],False)
        inspect(path,target)
