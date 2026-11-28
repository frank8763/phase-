"""Current immutable evidence ledger, real no-follow inventory and quota census."""
import gzip,hashlib,json,os,stat,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program'
CAP=S/'CAPACITY_AFTER_V2226_EXACT_CLEANUP.json'
CAP_SHA='cc30a634442583cdcb32235a9e51e4a8570adb355af3ae10057aae44e3e07048'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def raw_file(path):
    path=Path(path);before=path.lstat();assert stat.S_ISREG(before.st_mode)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        opened=os.fstat(fd);assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(opened.st_dev,opened.st_ino,opened.st_size,opened.st_mtime_ns)
        with os.fdopen(fd,'rb',closefd=False)as f:raw=f.read()
        after=os.fstat(fd);assert (opened.st_size,opened.st_mtime_ns,opened.st_ino,opened.st_dev)==(after.st_size,after.st_mtime_ns,after.st_ino,after.st_dev)
        assert len(raw)==after.st_size;return raw
    finally:os.close(fd)
def allocated(path):return int(subprocess.check_output(['du','-sx','-B1',str(path)],timeout=20).split()[0])
def member_set(root):
    result=set()
    def visit(directory):
        for entry in os.scandir(directory):
            kind=entry.stat(follow_symlinks=False).st_mode;p=Path(entry.path)
            if stat.S_ISDIR(kind):visit(p)
            else:
                assert stat.S_ISREG(kind)or stat.S_ISLNK(kind)
                result.add(str(p.relative_to(R)))
    visit(root);return result

def verify_inventory():
    base=R/'runs/v2181_combined_close_reservation'
    credit_raw=raw_file(base/'CLOSED_BAND_CREDIT.json');credit=json.loads(credit_raw)
    inventory_raw=raw_file(base/'CLOSED_BAND_INVENTORY.json.gz');assert sha(inventory_raw)==credit['inventory_sha256']
    inventory=json.loads(gzip.decompress(inventory_raw));assert len(inventory['rows'])==702
    bytes_hashed=0;links=0
    for row in inventory['rows']:
        p=R/row['path'];assert p.is_relative_to(R/'runs');st=p.lstat()
        if stat.S_ISLNK(st.st_mode):
            link=os.readlink(p);h=sha(os.fsencode(link));links+=1
        else:
            assert stat.S_ISREG(st.st_mode);link=None;raw=raw_file(p);h=sha(raw);bytes_hashed+=len(raw)
        current=dict(bytes=st.st_size,allocated=st.st_blocks*512,mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,link=link,sha256=h)
        assert all(row[k]==v for k,v in current.items()),'EXACT702_IDENTITY_OR_CONTENT_CHANGED:'+row['path']
    expected={v['path']for v in inventory['rows']};actual=set()
    for name in inventory['roots']:actual|=member_set(R/name)
    assert expected==actual and links==5
    proofs=credit['proof_paths_SHA256']
    assert all(sha(raw_file(R/n))==h for n,h in proofs.items()),'CLOSED_PROOF_SHA_CHANGED'
    math_path=S/'CLOSED_V2184_PREPARATION_BAND.json';math_raw=raw_file(math_path);closed=json.loads(math_raw)
    math_rows=closed['exact_inventory'];target=R/closed['target']
    actual_math={str(target.relative_to(R))}
    def all_entries(directory):
        for entry in os.scandir(directory):
            p=Path(entry.path);actual_math.add(str(p.relative_to(R)))
            if stat.S_ISDIR(entry.stat(follow_symlinks=False).st_mode):all_entries(p)
    all_entries(target);assert actual_math=={r['path']for r in math_rows}
    for row in math_rows:
        p=R/row['path'];st=p.lstat();link=os.readlink(p)if stat.S_ISLNK(st.st_mode)else None
        kind='symlink'if link is not None else'directory'if stat.S_ISDIR(st.st_mode)else'file'
        h=sha(os.fsencode(link))if link is not None else None if kind=='directory'else sha(raw_file(p))
        values=dict(kind=kind,bytes=st.st_size,allocated=st.st_blocks*512,mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,link=link,sha256=h)
        assert all(row[k]==v for k,v in values.items()),'CLOSED_MATH_IDENTITY_CHANGED'
    assert all(sha(raw_file(R/n))==h for n,h in closed['closure_proof_SHA256'].items())
    return dict(rows=702,linktexts=links,bytes_hashed=bytes_hashed,exact_member_sets_match=True,proof_SHA_count=len(proofs),
        closed_math_rows=len(math_rows),closed_math_proof_SHA_count=len(closed['closure_proof_SHA256']),closed_math_inventory_SHA256=sha(math_raw),
        proof_map_SHA256=sha(json.dumps(proofs,sort_keys=True,separators=(',',':')).encode()),
        inventory_sha256=sha(inventory_raw),credit_sha256=sha(credit_raw),new_credit=0)

class CurrentCensus:
    def __init__(self,output):
        raw=raw_file(CAP);assert sha(raw)==CAP_SHA,'IMMUTABLE_CAPACITY_LEDGER_CHANGED'
        self.ledger=json.loads(raw);l=self.ledger
        assert l['parent_storage_baseline']==14873092096 and l['original_global_cap']==16106127360
        assert l['new_all_prior_evidence_upper']==l['parent_all_prior_evidence_upper']-l['new_unique_duplicate_credit']==15143370752
        assert l['new_unique_duplicate_credit']==88276992 and l['original_metadata_cap']==8388608
        proof=raw_file(R/l['cleanup_barrier_path']);assert sha(proof)==l['cleanup_barrier_sha256']
        p=json.loads(proof);assert p['passed']and p['new_unique_verified_duplicate_credit_bytes']==88276992
        for path in p['exact_deleted_paths']:
            # This is only proof validation: never unlink anything or follow a
            # dangling path and mistake it for an absent candidate.
            try:(R/path).lstat()
            except FileNotFoundError:pass
            else:raise AssertionError('VERIFIED_DUPLICATE_PATH_REAPPEARED')
        self.output=Path(output).resolve();assert self.output.is_relative_to(R/'runs')
        self.boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip();self.snapshots=[]
    def measure(self,output,limits):
        assert Path(output).resolve()==self.output and self.output.is_dir()and not Path(output).is_symlink()
        assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==self.boot
        assert {k:limits[k]for k in ('storage_limit_bytes','maximum_task_evidence_bytes','remaining_archive_download_reserve_bytes','root_reserve_bytes')}==dict(storage_limit_bytes=16106127360,maximum_task_evidence_bytes=234881024,remaining_archive_download_reserve_bytes=285212672,root_reserve_bytes=536870912)
        own=allocated(self.output);actual=allocated(R/'runs')
        inherited=self.ledger['new_all_prior_evidence_upper']+4194304+8388608+own
        upper=max(inherited,actual)
        self.snapshots.append(dict(own_allocated=own,actual_runs_allocated=actual,immutable_inherited_upper=inherited,charged_upper=upper))
        return own,upper
    def install(self,original_quota_module):
        # Only the census callback changes; all original holds/grants/error
        # reserve/root/task admission equations and caps stay byte-identical.
        original_quota_module.base.measure=self.measure
        return original_quota_module.EvidenceQuota
