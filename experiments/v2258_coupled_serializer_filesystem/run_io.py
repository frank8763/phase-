"""Once, fresh inventory and exact writable root; no model owner created."""
import fcntl,hashlib,importlib.util,json,os,subprocess,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';FIX=R/'runs/v2258_coupled_serializer_filesystem'
def load(p,n):
    spec=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def ticks(pid):return Path('/proc',str(pid),'stat').read_text().split(') ',1)[1].split()[19]
def main():
    assert os.sched_getaffinity(0)=={5}and not FIX.exists()
    pre=json.loads((S/'COUPLED_SERIALIZER_IO_CHECKPOINT.json').read_bytes())['precharge'];assert time.time()-pre['created_unix']<900
    inventory=load(R/'experiments/v2242_current_census_binding/census.py','V2258_inventory').verify_inventory()
    for p in [R,R/'runs',S]:assert not p.is_symlink()and p.is_dir()
    FIX.mkdir()
    for label in ['normal','initial_only','available_gap','Nplus1_fault']:(FIX/label/'physics').mkdir(parents=True)
    (FIX/'IO_ONCE.json').write_text(json.dumps(dict(pid=os.getpid(),start_ticks=ticks(os.getpid()),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),scope='V2258_IO_ONLY_NO_SOURCE_MODELS',created_unix=time.time()))+'\n')
    ns=load(R/'experiments/v2241_parent_readonly_transport/namespace.py','V2258_namespace');command=ns.command(C/'worker.py');i=command.index('--chdir');command[i:i]=['--bind',str(FIX),str(FIX)]
    start=time.monotonic();child=subprocess.Popen(['taskset','-c','5','nice','-n','19',*command],cwd=R,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=dict(os.environ,PHASE_FILTER_METHOD='PSF'))
    identity=dict(pid=child.pid,start_ticks=ticks(child.pid));stdout,stderr=child.communicate(timeout=390)
    assert len(stdout)<=65536 and len(stderr)<=32768
    result=json.loads(stdout)if child.returncode==0 else dict(filesystem_checks_passed=False,first_error=stderr.decode(errors='replace')[-2000:])
    result.update(child=identity,child_reaped=True,returncode=child.returncode,stdout_sha256=hashlib.sha256(stdout).hexdigest(),stderr_sha256=hashlib.sha256(stderr).hexdigest(),fresh_inventory=inventory,wall_s=time.monotonic()-start,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in C.iterdir()if p.suffix in {'.py','.md'}},input_SHA256=pre['input'],created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=65536
    with(FIX/'RESULT.json').open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    assert int(subprocess.check_output(['du','-sx','-B1',str(FIX)]).split()[0])<=pre['maximum_IO_fixture_allocated']
    print(json.dumps(dict(passed=result['filesystem_checks_passed'],first_error=result.get('first_error'),wall_s=result['wall_s'],child_reaped=True)))
if __name__=='__main__':
    files=[]
    try:
        for name in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);files.append(f)
        main()
    finally:
        for f in files:f.close()
