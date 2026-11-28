"""One readonly actual census/quota check, distinct from scientific admission."""
import fcntl,hashlib,json,os,sys,time
from pathlib import Path
from .census import R,sha,ExactCleanupCensus,CERT_SHA,REPORT_SHA,CREDIT,OLD_UPPER,NEW_UPPER
from .binding import bind,BASE,GRANTED

def main(supplied):
    started=time.monotonic(); assert os.sched_getaffinity(0)=={5}
    locks=[]
    try:
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
        assert sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
        cert=supplied['certificate_raw'].encode();report=supplied['eligibility_raw'].encode()
        output=R/'runs/v2152_weekend_research_program'
        limits=dict(storage_limit_bytes=16106127360,maximum_task_evidence_bytes=234881024,
          remaining_archive_download_reserve_bytes=285212672,root_reserve_bytes=536870912)
        cls,census=bind(output,certificate_raw=cert,eligibility_raw=report)
        quota=cls(output,limits);proof=quota.admit(0,'READONLY_CENSUS_EQUATIONS_ONLY')
        snapshot=census.snapshots[-1]
        assert snapshot['immutable_inherited_upper']==NEW_UPPER+4194304+8388608+snapshot['own_allocated']
        assert snapshot['charged_upper']==max(snapshot['immutable_inherited_upper'],snapshot['actual_runs_allocated'])
        assert OLD_UPPER-NEW_UPPER==CREDIT and len(census.snapshots)==1
        negatives=[]
        def refuse(name,call):
            try:call()
            except (AssertionError,KeyError):negatives.append(name)
            else:raise AssertionError('NEGATIVE_ACCEPTED:'+name)
        refuse('certificate_byte_mutation',lambda:ExactCleanupCensus(output,certificate_raw=cert+b' ',eligibility_raw=report))
        refuse('eligibility_byte_mutation',lambda:ExactCleanupCensus(output,certificate_raw=cert,eligibility_raw=report+b' '))
        fake=json.loads(cert);fake['new_unique_credit_bytes']*=2
        refuse('double_credit_modified_certificate',lambda:ExactCleanupCensus(output,certificate_raw=json.dumps(fake).encode(),eligibility_raw=report))
        refuse('expanded_cap',lambda:census.measure(output,{**limits,'storage_limit_bytes':16106127361}))
        refuse('different_output',lambda:census.measure(R/'runs/v2181_combined_close_reservation',limits))
        refuse('unbound_install',lambda:census.install(None))
        refuse('unintercepted_grant',lambda:quota.prepare_grant(4096,phase='STOPPED_EVENT_PREPARATION',valid_for_s=1,external_writers=[]))
        assert len(census.snapshots)==1
        files=[BASE,GRANTED,R/'experiments/v2242_current_census_binding/census.py']
        print(json.dumps(dict(scope='V2275_EXACT_ALREADY_DELETED_CREDIT_CENSUS',passed=True,
          certificate_sha256=sha(cert),eligibility_sha256=sha(report),snapshot=snapshot,readonly_quota_proof=proof,
          future_namespace_seam=True,original_quota_equations_unchanged=True,new_provider_installed_in_actual_owner=False,
          negative_refusals=negatives,credit_adopted_from_prior_cleanup=CREDIT,new_credit_earned=0,
          old_upper=OLD_UPPER,new_upper=NEW_UPPER,inputs_required_as_fixed_raw_bytes=True,
          source_witnesses=[dict(path=str(p.relative_to(R)),sha256=sha(p.read_bytes()))for p in files],
          deleted_paths=[],new_output_files=0,Source_model_numeric_native_replay_audit=0,formal48_executed=0,
          common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,
          full_scientific_recording_and_physical_admission=False,
          unknowns=['complete writer/error/init worst capacity','actual Source/data/ELF/runtime globals','independent replay/auditor'],
          wall_s=time.monotonic()-started),separators=(',',':')))
    finally:
        for f in locks:f.close()
if __name__=='__main__':main(json.loads(sys.argv[1]))
