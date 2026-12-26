"""Read a digest-pinned Phase draft. Never run code, replace files, or follow symlinks."""
import argparse, collections, gzip, hashlib, io, json, os, re, shutil, stat, subprocess, tarfile, tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
base='repos/frank8763/phase-/releases/assets/'
def require(ok,what):
    if not ok:raise ValueError(what)
def fetch(info,folder):
    asset=info['asset_id'];size=info['bytes'];h=info['sha256']
    require(type(asset)==int and 0<size<120*2**20 and re.fullmatch('[0-9a-f]{64}',h),'Invalid archive metadata')
    dest=folder/str(asset)
    if dest.is_file() and dest.stat().st_size==size and hashlib.sha256(dest.read_bytes()).hexdigest()==h:return dest
    cli=shutil.which('gh') or str(root/'tools/phase_storage_20261107/vendor/gh')
    for attempt in range(3):
        hh=hashlib.sha256();count=0
        with dest.open('wb') as out,subprocess.Popen(['timeout','360',cli,'api',base+str(asset),'-H','Accept: application/octet-stream'],stdout=subprocess.PIPE) as proc:
            for b in iter(lambda:proc.stdout.read(1048576),b''):
                hh.update(b);out.write(b);count+=len(b)
            if proc.wait()==0 and count==size and hh.hexdigest()==h:return dest
    raise IOError('Download or SHA-256 verification failed for asset '+str(asset))
def safe(p):
    f=Path(p)
    require(str(f)==p and not f.is_absolute() and len(f.parts)>0 and not {'.','..','.git',''}&set(f.parts),'Unsafe path '+p)
    return f
def target(dest,p,create=False):
    f=safe(p);here=dest
    for part in f.parts[:-1]:
        here=here/part
        require(not here.is_symlink(),'Symlink parent '+str(here))
        if create:here.mkdir(exist_ok=True)
        require(not here.exists() or here.is_dir(),str(here))
    return here/f.name
def install(dest,p,data,mode):
    out=target(dest,p,True)
    require(not out.is_symlink(),str(out))
    if out.exists():
        require(out.is_file() and out.read_bytes()==data,'Conflicting file '+p)
        return 'identical'
    with tempfile.NamedTemporaryFile(dir=out.parent) as t:
        t.write(data);t.flush();os.fchmod(t.fileno(),mode&0o777);os.fsync(t.fileno())
        os.link(t.name,out)
    return 'restored'
def run(cmd,paths,dest,folder,catalog):
    require(catalog['release_id']==498695931,'Wrong release')
    index={p:(n,h,m,a)for p,n,h,m,a in catalog['files']}
    require(len(index)==len(catalog['files']),'Duplicate path')
    aliases=catalog['links'];source={}
    for p,link in aliases.items():
        safe(p);q=os.path.normpath(os.path.join(os.path.dirname(p),link))
        require(not os.path.isabs(link) and q in index and p not in index,'Bad link '+p)
        source[p]=q
    names=set()
    for name in paths:
        if name=='@v3731-inputs':
            names.update(catalog['v3731_inputs']);continue
        key=str(safe(name.rstrip('/')))
        found={p for p in (*index,*aliases) if p==key or p.startswith(key+'/')}
        require(found,'Not in snapshot: '+name);names.update(found)
    if cmd=='list':
        for p in sorted(names):print(p,'-> '+source[p] if p in source else str(index[p][0])+' bytes')
        return
    links=names&source.keys();names.difference_update(links)
    names.update(source[p] for p in links)
    results=collections.Counter()
    wanted=collections.defaultdict(lambda:collections.defaultdict(list))
    for p in sorted(names):
        n,h,m,a=index[p];safe(p);require(0<=n<120*2**20 and re.fullmatch('[a-f0-9]{64}',h),p)
        if cmd=='restore':
            q=target(dest,p)
            require(not q.is_symlink(),str(q))
            if q.exists():
                require(q.is_file() and q.stat().st_size==n and hashlib.sha256(q.read_bytes()).hexdigest()==h,'Conflict '+p)
                results['identical']+=1;continue
        wanted[a][h].append(p)
    for a,items in wanted.items():
        f=fetch(catalog['assets'][a],folder);seen=set()
        with subprocess.Popen(['zstd','-qdc',str(f)],stdout=subprocess.PIPE) as z:
            with tarfile.open(fileobj=z.stdout,mode='r|',bufsize=262144) as t:
                for e in t:
                    if e.name not in items:continue
                    require(e.isfile() and e.name not in seen and 0<=e.size<120*2**20,'Invalid member')
                    b=t.extractfile(e).read()
                    require(hashlib.sha256(b).hexdigest()==e.name,'Wrong content')
                    for p in items[e.name]:
                        n,h,m,_=index[p];require(len(b)==n,p)
                        results[install(dest,p,b,m) if cmd=='restore' else 'verified']+=1
                    seen.add(e.name)
            z.stdout.read();require(z.wait()==0 and seen==set(items),'Missing member '+a)
        f.unlink()
    if cmd=='restore':
        for p in sorted(links):
            out=target(dest,p,True)
            require((dest/source[p]).is_file() and (out.parent/aliases[p]).resolve()==dest/source[p],p)
            if out.is_symlink():require(os.readlink(out)==aliases[p],p)
            else:os.symlink(aliases[p],out)
    results['links']=len(links);print(json.dumps(dict(results),sort_keys=True))
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['list','verify','restore']);cli.add_argument('paths',nargs='+')
    cli.add_argument('--dest',type=Path,help='Explicit output directory, required for restore')
    args=cli.parse_args()
    if args.action=='restore':
        if not args.dest:cli.error('restore requires --dest')
        dest=args.dest.absolute();require(dest.resolve()==dest,'Symlink in output path')
        dest.mkdir(parents=True,exist_ok=True)
    else:dest=None
    cache=root/'runs'
    require(not cache.is_symlink(),'Archive cache cannot be a symlink')
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache,prefix='.phase-recovery-') as tmp:
        folder=Path(tmp)
        info=json.loads((here/'ACCESS.json').read_text())
        catalog=json.loads(gzip.decompress(fetch(info,folder).read_bytes()))
        run(args.action,args.paths,dest,folder,catalog)
if __name__=='__main__':main()
