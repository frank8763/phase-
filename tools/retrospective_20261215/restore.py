"""List, verify, or restore one archive subset. No model execution. Never overwrite a file."""
from pathlib import Path
import json,os,hashlib,sys,shutil,re,gzip,tarfile,subprocess,tempfile,collections,argparse,contextlib
root=Path(__file__).resolve().parents[2]
os.chdir(root)
base=Path('records/retrospective_20261215')
repo='repos/frank8763/phase-'
cli=shutil.which('gh') or 'tools/phase_storage_20261107/vendor/gh'
def read(name):
    p=base/name
    return json.load(gzip.open(p,'rt') if name.endswith('.gz') else open(p))
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
    return h.hexdigest()
def safe(p):
    f=Path(p)
    if not f.parts or f.is_absolute() or f.parts[0] not in ('runs','docs','experiments','records','tools','evidence') or '..' in f.parts or f.resolve()!=root/f or any(x.is_symlink() for x in [f,*f.parents]):raise ValueError('Invalid path '+p)
    return f
def stream(args,path,s,h,append):
    check=hashlib.sha256();size=0
    with subprocess.Popen(['timeout','420',*args],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as process,path.open('ab' if append else 'xb') as f:
        for block in iter(lambda:process.stdout.read(1048576),b''):
            check.update(block);size+=len(block);f.write(block)
        if process.wait() or size!=s or check.hexdigest()!=h:raise ValueError('Download or digest failed. No file installed.')
def load():
    old=read('GITHUB_SNAPSHOT.json.gz')
    assets={v['id']:(v['size'],v['digest'][7:]) for r in old['releases'] for v in r['assets']}
    new=read('ASSETS.json')
    for v in new['assets']:assets[v['asset_id']]=(v['bytes'],v['sha256'])
    byname={v['name']:v['asset_id'] for v in new['assets']}
    archive={};items={}
    def enter(p,s,h,m,k,member):
        if not re.fullmatch('[0-9a-f]{64}',h):raise ValueError('Invalid digest')
        items[p]=(s,h,m,k,member)
    prior=read('legacy-paths.json.gz')
    for k,v in prior['sources'].items():archive['old-'+k]=[('asset',n,*assets[n]) for n in v['asset_ids']]
    for p,s,h,m,k in prior['files']:enter(p,s,h,m,'old-'+str(k),p)
    git=read('gitpaths.json.gz');modes=read('git-modes.json.gz')
    for k,v in git['groups'].items():
        archive[k]=[('git',part['blob'],part['size'],part['sha256']) for part in v['parts']]
        for p,(s,h) in v['files'].items():
            if p in modes and p not in items:enter(p,s,h,modes[p],k,p)
    for which in ('late','early','cache'):
        for p,s,h,m,k in read(which+'-paths.json.gz')['files']:
            if k not in byname:raise ValueError('Unverified or missing data block '+k)
            n=byname[k];archive[k]=[('asset',n,*assets[n])];enter(p,s,h,m,k,h)
    for p,s,h,m,src in read('alias-paths.json.gz'):
        if src not in items:raise ValueError('Unavailable alias target '+src)
        ss,hh,_,k,name=items[src]
        if (ss,hh)!=(s,h):raise ValueError('Alias mismatch')
        enter(p,s,h,m,k,name)
    return archive,items
@contextlib.contextmanager
def unpack(path):
    if path.open('rb').read(4)==bytes.fromhex('28b52ffd'):
        with subprocess.Popen(['zstd','-qdc',str(path)],stdout=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout,mode='r|') as f:yield f
            proc.stdout.read()
            if proc.wait():raise ValueError('zstd decode failed')
    else:
        with tarfile.open(path,'r|*') as f:yield f
def restore(archive,items,names,write):
    groups=collections.defaultdict(lambda:collections.defaultdict(list))
    for p in names:
        s,h,mode,key,member=items[p];f=safe(p)
        if write and f.exists():
            if not f.is_file() or f.stat().st_size!=s or digest(f)!=h:raise ValueError('Different file already present: '+p)
            print('unchanged',p);continue
        groups[key][member].append(p)
    if groups:safe('runs').mkdir(exist_ok=True)
    for key,wanted in groups.items():
        with tempfile.TemporaryDirectory(dir='runs',prefix='.recovery-') as work:
            path=Path(work)/'archive'
            for i,(kind,n,s,h) in enumerate(archive[key]):
                if kind=='asset':args=[cli,'api',repo+'/releases/assets/'+str(int(n)),'-H','Accept: application/octet-stream']
                else:
                    if not re.fullmatch('[0-9a-f]{40}',n):raise ValueError(n)
                    args=['git','cat-file','blob',n] if subprocess.run(['git','cat-file','-e',n],capture_output=True).returncode==0 else [cli,'api',repo+'/git/blobs/'+n,'-H','Accept: application/vnd.github.raw+json']
                stream(args,path,s,h,i>0)
            found=set()
            with unpack(path) as tar:
                for f in tar:
                    keyname=f.name.removeprefix('./')
                    if keyname not in wanted:continue
                    if not f.isfile() or keyname in found:raise ValueError(keyname)
                    found.add(keyname);data=tar.extractfile(f).read();sha=hashlib.sha256(data).hexdigest()
                    for p in wanted[keyname]:
                        s,h,mode,*_=items[p]
                        if len(data)!=s or sha!=h:raise ValueError('Member mismatch: '+p)
                        if write:
                            file=safe(p);file.parent.mkdir(parents=True,exist_ok=True)
                            staged=Path(work)/'checked';staged.write_bytes(data);staged.chmod(mode&0o777)
                            os.link(staged,file);staged.unlink()
                        print('restored' if write else 'verified',p,sha,flush=True)
            if set(wanted)!=found:raise ValueError(('Missing members',list(set(wanted)-found)[:5]))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['list','verify','restore']);parser.add_argument('prefix',nargs='+')
    args=parser.parse_args();archive,items=load()
    names=set()
    for z in args.prefix:
        selected={p for p in items if p==z.rstrip('/') or p.startswith(z.rstrip('/')+'/')}
        if not selected:parser.error('No matching file or directory in this catalogue: '+z)
        names.update(selected)
    names=sorted(names)
    if args.action=='list':
        for p in names:print(p,items[p][0],items[p][3])
    else:restore(archive,items,names,args.action=='restore')
