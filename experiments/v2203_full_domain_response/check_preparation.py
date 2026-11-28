"""Cap arithmetic and actual unadmitted CLI; no run-root or Source creation."""
import datetime
import hashlib
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from budget import R,S,proposal,partition

C = Path(__file__).resolve().parent
P = R/'runs/v2152_weekend_research_program'

def main():
    assert os.sched_getaffinity(0)=={5} and not S.exists()
    caps=proposal(); assert partition()==dict(metadata=0,preparation=0,payload=0,transport=0)
    cli=subprocess.run(['/usr/bin/python3.12','-B',str(C/'entry.py')],cwd=R,capture_output=True,timeout=10)
    assert cli.returncode==77 and not cli.stderr and json.loads(cli.stdout)['refused_before_numerical_import']
    spec=importlib.util.spec_from_file_location('v2203_original_Phase_namespace_preparation',R/'tools/isolate.py')
    namespace=importlib.util.module_from_spec(spec);spec.loader.exec_module(namespace)
    isolated=subprocess.run(namespace.command(C/'entry.py',writable=False),cwd=R,capture_output=True,timeout=20)
    assert isolated.returncode==77 and not isolated.stderr and json.loads(isolated.stdout)['refused_before_numerical_import']
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    result=dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        scope='NEW_FULL_DOMAIN_RESPONSE_SCOPE_PREPARATION_NOT_ADMITTED',caps=caps,
        exact_metadata_directories=3,exact_metadata_smallfile_slots_including_swap=6,
        host_unadmitted_CLI=77,real_Phase_readonly_namespace_unadmitted_CLI=77,
        real_Phase_CLI_stdout_sha256=hashlib.sha256(isolated.stdout).hexdigest(),
        new_run_root_created=False,Source_or_original_numeric_module_or_model_or_physics=0,
        production_authority_unimplemented_always_refuses=True,
        source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.is_file()},
        old120_mechanism20_new8_unchanged=True,
        pending=['All actual source/indices inside preparation4MiB before freeze',
                 'Fresh closed inventory/budget check immediately before any root creation',
                 'Production loader+cache+alias+native/data closure',
                 'Bounded single STATE lifecycle/once/owner/runtime/recovery implementation',
                 'One real Source qualification, solepush/ref and allactualremote closure',
                 'One currentboot doublelocked CPU2 numerical owner onlyafterallgates'])
    raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=8192
    out=P/'FULL_DOMAIN_SCOPE_PREPARATION.json';assert not out.exists()
    with out.open('xb')as f:f.write(raw)
    print(json.dumps(dict(passed=True,metadata_cap=caps['metadata_cap'],parallel_committed=caps['parallel_committed'],real_Phase_CLI=77,new_root=False,original_execution=0)))

if __name__=='__main__':main()
