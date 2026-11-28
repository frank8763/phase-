"""New exact writable IO root inside original Phase readonly namespace."""
import fcntl,hashlib,importlib.util,json,os,subprocess,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent;FIX=R/'runs/v2248_planned_exception_filesystem'
def load(path,name):
    sp=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def startticks(pid):return int(Path('/proc',str(pid),'stat').read_text().split(') ',1)[1].split()[19])
def main():
    assert os.sched_getaffinity(0)=={5};out=S/'PLANNED_EXCEPTION_FILESYSTEM.json';assert not out.exists()and not FIX.exists()
    pre=json.loads((S/'PLANNED_EXCEPTION_FILESYSTEM_PRECHARGE.json').read_bytes());assert time.time()-pre['created_unix']<900
    census=load(R/'experiments/v2242_current_census_binding/census.py','V2248_current_inventory')
    inventory=census.verify_inventory()
    # Guard the actual new root ancestors before binding/writing any IO path.
    for parent in [R,R/'runs',S]:assert parent.is_dir()and not parent.is_symlink()
    FIX.mkdir();(FIX/'returned').mkdir();(FIX/'unknown').mkdir()
    once=FIX/'IO_ONCE.json';once.write_text(json.dumps(dict(scope='V2248_IO_ONLY_NO_SOURCE_OR_PHYSICAL_AUTHORITY',pid=os.getpid(),startticks=startticks(os.getpid()),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),created_unix=time.time()))+'\n')
    with once.open('rb')as f:os.fsync(f.fileno())
    namespace=load(R/'experiments/v2241_parent_readonly_transport/namespace.py','V2248_readonly_Phase');cmd=namespace.command(C/'worker.py');i=cmd.index('--chdir');cmd[i:i]=['--bind',str(FIX),str(FIX)]
    before=time.monotonic();child=subprocess.Popen(['taskset','-c','5','nice','-n','19',*cmd],cwd=R,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    pid=child.pid;ticks=startticks(pid)
    stdout,stderr=child.communicate(timeout=330);assert len(stdout)<=32768 and len(stderr)<=32768
    assert child.returncode==0,'IO_CHILD_FAILED:'+stderr.decode(errors='replace')[-1000:]
    result=json.loads(stdout);result.update(parent_child_pid=pid,parent_child_startticks=ticks,child_reaped=True,child_stdout_SHA256=hashlib.sha256(stdout).hexdigest(),child_stderr_SHA256=hashlib.sha256(stderr).hexdigest(),namespace_all_persistent_RO_except_exact_IO_root=True,fresh_inventory=inventory,wall_s=time.monotonic()-before,
        source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in C.iterdir()if p.suffix in('.py','.md')},input_SHA256=pre['input'],created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=16384
    with out.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps(dict(passed=result['filesystem_checks_passed'],first_error=result.get('first_error'),files=len(result['fixture_cleanup_manifest']),wall_s=result['wall_s'])))
if __name__=='__main__':
    handles=[]
    try:
        for name in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);handles.append(f)
        main()
    finally:
        for f in handles:f.close()
