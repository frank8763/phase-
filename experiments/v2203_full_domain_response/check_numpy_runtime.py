"""Run the bounded read-only worker; preserve stdout or first failure once."""
import datetime,hashlib,importlib.util,json,os,subprocess,time
from pathlib import Path
from budget import R,S

C=Path(__file__).resolve().parent
P=R/'runs/v2152_weekend_research_program'

def main():
    assert os.sched_getaffinity(0)=={5}and not S.exists()
    output=P/'NUMPY_READONLY_RUNTIME_PREFLIGHT.json';assert not output.exists()
    spec=importlib.util.spec_from_file_location('v2203_original_Phase_namespace_numpy_preparation',R/'tools/isolate.py')
    namespace=importlib.util.module_from_spec(spec);spec.loader.exec_module(namespace)
    command=namespace.command(C/'numpy_runtime_worker.py',writable=False)
    command=['taskset','-c','0','nice','-n','19',*command]
    worker=subprocess.run(command,cwd=R,capture_output=True,timeout=120)
    assert len(worker.stdout)+len(worker.stderr)<=98304
    if worker.returncode or worker.stderr:
        value=dict(passed=False,scope='ONE_NUMPY_READONLY_WORKER_FAILURE_NO_RETRY',returncode=worker.returncode,
                   stdout_hex=worker.stdout.hex(),stderr=worker.stderr.decode(errors='replace'),
                   original_Source_model_physics=0)
        raw=json.dumps(value,separators=(',',':')).encode()+b'\n';assert len(raw)<=98304
        with output.open('xb')as f:f.write(raw)
        raise AssertionError('NUMPY_READONLY_WORKER_FAILED_RECORD_PRESERVED')
    value=json.loads(worker.stdout);assert value['passed']and value['constant_array_checks']==3
    with output.open('xb')as f:f.write(worker.stdout)
    print(json.dumps(dict(passed=True,python=value['Python'].split()[0],numpy=value['numpy_version'],
        installed_file_count=len(value['installed_files']),mapped_ELF_count=len(value['mapped_ELF_paths']),
        original_execution=0,bytes=len(worker.stdout),sha256=hashlib.sha256(worker.stdout).hexdigest())))

if __name__=='__main__':main()
