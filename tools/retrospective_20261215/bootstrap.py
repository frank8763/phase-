"""Install an authenticated Phase recovery catalogue. Write only new files, never evaluate downloaded code."""
from restore import *
def install(path,write=False):
    with tarfile.open(path,'r:gz') as tar:
        entries=tar.getmembers();names={v.name for v in entries}
        if len(entries)!=len(names) or not all(e.isfile() for e in entries):raise ValueError('Duplicate or non-regular member')
        manifest=json.load(tar.extractfile('KIT_MANIFEST.json'))
        if set(manifest)|{'KIT_MANIFEST.json'}!=names:raise ValueError('Unexpected members')
        add=[]
        for p,(s,h) in manifest.items():
            f=safe(p)
            if str(f)!=p or not p.startswith(('records/retrospective_20261215/','tools/retrospective_20261215/','docs/paper_ras/working_20261126/','runs/paper_ras_renewal_20261215/')):raise ValueError(p)
            data=tar.extractfile(p).read()
            if len(data)!=s or hashlib.sha256(data).hexdigest()!=h:raise ValueError('Invalid member '+p)
            if f.exists():
                if not f.is_file() or digest(f)!=h:raise ValueError('Would overwrite: '+p)
            else:add.append(f)
        if write:
            for f in add:
                f.parent.mkdir(exist_ok=True,parents=True)
                with f.open('xb') as dest:dest.write(tar.extractfile(str(f)).read())
        print('Checked',len(manifest),'files. Installed',len(add) if write else 0)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['verify','install']);args=parser.parse_args()
    safe('runs').mkdir(exist_ok=True)
    pointers=json.loads(Path(__file__).with_name('RECOVERY.json').read_text())
    for info in pointers:
        with tempfile.TemporaryDirectory(dir='runs',prefix='.bootstrap-') as w:
            p=Path(w)/'packet'
            stream([cli,'api',repo+'/releases/assets/'+str(int(info['asset_id'])),'-H','Accept: application/octet-stream'],p,info['bytes'],info['sha256'],False)
            install(p,args.action=='install')
