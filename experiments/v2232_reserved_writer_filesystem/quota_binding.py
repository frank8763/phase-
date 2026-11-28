"""Actual unchanged quota/holds, independently conservative Phase-only census."""
import hashlib,importlib.util,json,os,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program'
CAP=S/'CAPACITY_AFTER_V2226_EXACT_CLEANUP.json'
ledger=json.loads(CAP.read_bytes())
assert ledger['parent_storage_baseline']==14873092096 and ledger['original_global_cap']==16106127360
proof=R/ledger['cleanup_barrier_path']
assert hashlib.sha256(proof.read_bytes()).hexdigest()==ledger['cleanup_barrier_sha256']
assert json.loads(proof.read_bytes())['passed']

def allocated(path):return int(subprocess.check_output(['du','-sx','-B1',str(path)],timeout=20).split()[0])

def create(output):
    assert os.sched_getaffinity(0)=={5}
    output=Path(output).resolve();assert output.is_relative_to(S/'V2232_RESERVED_WRITER_FIXTURE')
    path=R/'experiments/v2151_psf_wrapper_identity_binding/granted_quota.py'
    spec=importlib.util.spec_from_file_location('V2232_original_granted_quota_IO_only',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    snapshots=[]
    def measure(actual_output,limits):
        assert Path(actual_output)==output and limits['storage_limit_bytes']==16106127360
        own=allocated(output);actual_runs=allocated(R/'runs')
        inherited=ledger['new_all_prior_evidence_upper']+ledger['original_metadata_cap']+4*1024**2+own
        upper=max(inherited,actual_runs)
        snapshots.append(dict(task_actual_allocated=own,actual_runs_allocated=actual_runs,inherited_conservative_upper=inherited,charged_upper=upper))
        return own,upper
    module.base.measure=measure
    limits=dict(storage_limit_bytes=16106127360,maximum_task_evidence_bytes=224*1024**2,remaining_archive_download_reserve_bytes=272*1024**2,root_reserve_bytes=512*1024**2)
    quota=module.EvidenceQuota(output,limits)
    quota.bind_external_names([]);quota.write_enforcement_active=True
    return quota,snapshots,path,module.base
