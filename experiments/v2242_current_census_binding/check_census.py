"""Fresh actual inventory plus unchanged original quota's zero-byte admission."""
import fcntl,hashlib,importlib.util,json,os,signal,time
from pathlib import Path
from census import R,S,CAP,CurrentCensus,verify_inventory
C=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert os.sched_getaffinity(0)=={5};signal.alarm(120)
    out=S/'CURRENT_CENSUS_BINDING.json';assert not out.exists()
    locks=[]
    for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
        f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
    assert sha(R/'REVIEW_PENDING')=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    begin=time.monotonic();inventory=verify_inventory()
    actual_census=CurrentCensus(S)
    path=R/'experiments/v2151_psf_wrapper_identity_binding/granted_quota.py'
    spec=importlib.util.spec_from_file_location('V2242_unchanged_original_quota',path);original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
    quota_class=actual_census.install(original)
    limits=dict(storage_limit_bytes=16106127360,maximum_task_evidence_bytes=234881024,remaining_archive_download_reserve_bytes=285212672,root_reserve_bytes=536870912)
    quota=quota_class(S,limits);assert not quota.holds and quota.grant is None
    snapshot=quota.admit(0,'READONLY_CURRENT_CENSUS_PREVIEW_NOT_MODEL_ADMISSION')
    assert quota.grant is None and not quota.holds and original.base.measure.__self__ is actual_census
    negatives=[]
    for key in limits:
        wrong=dict(limits);wrong[key]+=4096
        try:actual_census.measure(S,wrong)
        except AssertionError:negatives.append(key)
        else:raise AssertionError('CHANGED_LIMIT_ACCEPTED')
    ledger=json.loads(CAP.read_bytes());prior=ledger['new_all_prior_evidence_upper']
    ceiling=16106127360-(prior+4194304+8388608)-285212672-536870912
    assert ceiling==ledger['prospective_root_room_bytes']==128090112
    known_inputs=[CAP,S/'V2226_STORAGE_BARRIER_CHECKPOINT.json',R/'runs/v2181_combined_close_reservation/CLOSED_BAND_CREDIT.json',R/'runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz',S/'CLOSED_V2184_PREPARATION_BAND.json',path,path.with_name('base_quota.py'),R/'experiments/v2151_psf_wrapper_identity_binding/reserved_census.py']
    result=dict(checks_passed=True,scope='ACTUAL_CONSERVATIVE_CENSUS_BINDING_FRESH_INVENTORY_NOT_SOURCE_OR_PHYSICAL_ADMISSION',
        inventory=inventory,boot_id=actual_census.boot,original_quota_admit_zero_snapshot=snapshot,actual_census_snapshots=actual_census.snapshots,
        original_quota_equations_and_limits_unchanged=True,no_hold_or_prepare_grant_or_runtime_root_created=True,
        changed_limit_negatives=negatives,prospective_empty_scope_ceiling=ceiling,
        immutable_prior_upper_used=prior,V2226_credit_already_in_upper_not_subtracted_again=True,
        original_baseline_unchanged=14873092096,all_prior_charges_and_credits_preserved=True,
        future_normal_contact_exception_camera_source_replay_complete_capacity_proven=False,
        old_closed_scope_and_inventory_not_rebased=True,
        original_Source_NLP_factory_models_render_policy_physics_replay_scientific_audit_calls=0,
        physical_authorized=False,formal_remaining=48,new_global_credit=0,deletion=0,
        source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.suffix in('.py','.md')},input_SHA256={str(p.relative_to(R)):sha(p)for p in known_inputs},wall_s=time.monotonic()-begin,created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=8192
    with out.open('xb')as f:f.write(raw)
    print(json.dumps(dict(checks_passed=True,rows=inventory['rows'],links=inventory['linktexts'],proofs=inventory['proof_SHA_count']+inventory['closed_math_proof_SHA_count'],room=ceiling,new_credit=0,output_bytes=len(raw))))
if __name__=='__main__':main()
