"""Real resource/OutputBoundary integration; no model or Source retry.

The original ionice command/status and strict output confinement stay intact.
Only stdout/stderr use the owner's already bounded descriptors1/2. This test
does not admit an initializer, runtime, algorithm or scientific prerequisite.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import types

R=Path(__file__).resolve().parents[2]


def main(method,output):
    # Direct isolated scripts do not inherit the repository import root.
    sys.path.insert(0,str(R))
    from experiments.v2333_manual_four_cpu.resource_policy import install
    policy=install(method)
    from experiments.manual_four_lane.import_sources import resource_console,RESOURCE
    from experiments.manual_four_lane.lane_source import derive
    origin=R/RESOURCE;raw=origin.read_bytes();cpu=derive(raw,str(origin),method)
    body=resource_console(cpu['raw']);compile(body,str(origin),'exec',dont_inherit=True)
    from experiments.v2333_manual_four_cpu.quota import build
    from experiments.v2333_manual_four_cpu.budget import GroupBudget
    root=R/'runs/manual_overnight_source_scope'
    reservation=json.loads((root/'GROUP_RESERVATION.json').read_bytes())
    limits=json.loads((root/'qualification'/method/'LIMITS_DRAFT.json').read_bytes())
    quota_type,proof=build(method,GroupBudget(reservation['charged_before_group']),output,
        measure_own=lambda _:sum(p.lstat().st_blocks*512 for p in [output,*output.rglob('*')]))
    quota=quota_type(output,limits);quota.bind_external_names([]);quota.write_enforcement_active=True
    quota.prepare_grant(1024**2,phase='CANONICAL_INITIALIZER_PREPARATION',valid_for_s=30,external_writers=[])
    path=R/'experiments/v1436_pathlib_control_rename/bounded_io.py'
    spec=importlib.util.spec_from_file_location('actual_original_io',path)
    io=importlib.util.module_from_spec(spec);spec.loader.exec_module(io)
    forbidden=output.parent/'FORBIDDEN_WRITE_PROBE'
    if forbidden.exists():raise ValueError('FRESH_FORBIDDEN_NEGATIVE_PATH_REQUIRED')
    with io.OutputBoundary(output,quota.charge_write):
        module=types.ModuleType('actual_resource_policy_owner_pipe_repair');module.__file__=str(origin)
        exec(compile(body,str(origin),'exec',dont_inherit=True),vars(module))
        observed=module.apply()
        if observed['cpu_affinity']!=policy['actual_thread_affinities'][str(os.getpid())]:
            raise ValueError('ACTUAL_RESOURCE_CPU_CHANGED')
        try:forbidden.write_bytes(b'never written')
        except AssertionError as e:
            if str(e)!='BOUNDED_OUTPUT_PATH_ESCAPE':raise
        else:raise ValueError('OUTSIDE_REGULAR_FILE_WRITE_NOT_REFUSED')
        if forbidden.exists():raise ValueError('NEGATIVE_CREATED_EXTERNAL_FILE')
        result=dict(scope='ACTUAL_RESOURCE_POLICY_ORIGINAL_OUTPUT_BOUNDARY_JOIN_ONLY',
            method=method,passed=True,resource_apply_returned=True,
            original_ionice_check_true_timeout3_unchanged=True,
            stdout_fd=1,stderr_fd=2,no_devnull_whitelist=True,
            outside_regular_file_refused_before_write=True,
            cpu_predicate_erasure_verified=True,resource_IO_AST_erasure_verified=True,
            actual_policy=observed,origin_sha256=hashlib.sha256(raw).hexdigest(),
            derived_sha256=hashlib.sha256(body).hexdigest(),original_quota=proof,
            Source_runtime_initializer_retries=0,models=0,actual_native=0,
            algorithm_starts=0,formal48=0,full_runtime_qualified=False)
        data=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
        with(output/'RESULT.json').open('xb')as f:f.write(data);f.flush()
        with(output/'RESULT.json').open('rb')as f:os.fsync(f.fileno())
    print(json.dumps(dict(method=method,passed=True,models=0,formal48=0)),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--method',required=True,choices=['PSF','PCBF','SCCR']);p.add_argument('--output',type=Path,required=True);a=p.parse_args();main(a.method,a.output)
