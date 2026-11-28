"""Adopt one exact already-applied cleanup proof; never infer free-space credit."""
import json, os
from pathlib import Path
from experiments.v2242_current_census_binding.census import CurrentCensus as ParentCensus
from experiments.v2242_current_census_binding.census import R, allocated, raw_file, sha

CERT_SHA='c492efc11d9bf69d3c2e610e0d5de7da43c1f35e30113a493c2aa3b8911d774e'
REPORT_SHA='03ce1ad00c790c432e6e04930341d3c63de869b9dee8be3fea18e0a13704ee74'
CREDIT=43200512
OLD_UPPER=15143370752
NEW_UPPER=15100170240
PATHS=(
 'runs/v1366_canonical_timed_lattice/archive/evidence.tar.gz',
 'runs/v1367_shared_recovery_component/archive/evidence.tar.gz',
 'runs/v1368_rolling_map_entry/archive/evidence.tar.gz',
)

def identity(name):
    p=R/name
    assert str(p.relative_to(R))==name and '..' not in Path(name).parts
    # No source/part ancestor may be substituted with a symlink.
    assert all(not parent.is_symlink() for parent in [p,*p.parents] if parent.is_relative_to(R))
    before=p.lstat(); raw=raw_file(p); after=p.lstat()
    keys=lambda s:(s.st_size,s.st_blocks,s.st_mtime_ns,s.st_dev,s.st_ino,s.st_nlink)
    assert keys(before)==keys(after)
    return dict(path=name,bytes=after.st_size,allocated=after.st_blocks*512,sha256=sha(raw),
                mtime_ns=after.st_mtime_ns,device=after.st_dev,inode=after.st_ino,nlink=after.st_nlink)

class ExactCleanupCensus(ParentCensus):
    def __init__(self,output,*,certificate_raw,eligibility_raw):
        # A future source builder must restore these exact fixed inputs. Never
        # read the mutable current handoff or accept a caller-computed digest.
        assert type(certificate_raw)is bytes and sha(certificate_raw)==CERT_SHA,'FIXED_POSTDELETE_CERTIFICATE_REQUIRED'
        assert type(eligibility_raw)is bytes and sha(eligibility_raw)==REPORT_SHA,'FIXED_EXACT_ELIGIBILITY_REQUIRED'
        cert=json.loads(certificate_raw); report=json.loads(eligibility_raw)
        assert cert['state']=='CLOSED_ACTUAL_REMOTE_VERIFIED_TRANSPORT_DUPLICATES_DELETED'
        assert cert['actual_remote_block_member_whole_index_SHA']is True and cert['claims']=='SCPRAID0D1D2'
        assert cert['old_actual_git_part_whole_member_index_verified']is True
        assert cert['qualified_readout_sha256']==REPORT_SHA and cert['new_unique_credit_bytes']==CREDIT
        assert tuple(cert['exact_deleted_paths'])==PATHS
        assert cert['parent_all_prior_evidence_upper']==OLD_UPPER and cert['new_all_prior_evidence_upper']==NEW_UPPER
        assert cert['original_baseline']==14873092096 and cert['all_old_credits_and_caps_unchanged']is True
        assert cert['full_scientific_recording_and_physical_admission']is False
        assert report['passed']is True and report['unique_prospective_allocated_credit']==CREDIT
        assert tuple(row['path']for row in report['candidates'])==PATHS
        assert sum(row['allocated']for row in report['candidates'])==CREDIT
        assert len(report['retained_parts_and_anchors'])==8
        super().__init__(output)
        assert self.ledger['new_all_prior_evidence_upper']==OLD_UPPER
        self.old_deleted=tuple(json.loads(raw_file(R/self.ledger['cleanup_barrier_path']))['exact_deleted_paths'])
        assert not set(self.old_deleted)&set(PATHS)
        self.credit_proof=cert; self.retained=tuple(report['retained_parts_and_anchors'])
        self.new_upper=self.ledger['new_all_prior_evidence_upper']-CREDIT
        assert self.new_upper==NEW_UPPER
        self.revalidate_credit()

    def revalidate_credit(self):
        for name in (*self.old_deleted,*PATHS):
            try:(R/name).lstat()
            except FileNotFoundError:pass
            else:raise AssertionError('CREDITED_PATH_REAPPEARED:'+name)
        for row in self.retained:
            assert identity(row['path'])==row,'RETAINED_PART_OR_ANCHOR_CHANGED:'+row['path']

    def measure(self,output,limits):
        assert Path(output).resolve()==self.output and self.output.is_dir()and not Path(output).is_symlink()
        assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==self.boot
        assert {k:limits[k]for k in ('storage_limit_bytes','maximum_task_evidence_bytes','remaining_archive_download_reserve_bytes','root_reserve_bytes')}==dict(storage_limit_bytes=16106127360,maximum_task_evidence_bytes=234881024,remaining_archive_download_reserve_bytes=285212672,root_reserve_bytes=536870912)
        self.revalidate_credit()
        own=allocated(self.output); actual=allocated(R/'runs')
        inherited=self.new_upper+4194304+8388608+own
        # Subtraction occurs in the inherited ledger exactly once, BEFORE max.
        upper=max(inherited,actual)
        self.snapshots.append(dict(own_allocated=own,actual_runs_allocated=actual,
          immutable_inherited_upper=inherited,charged_upper=upper,applied_unique_credit=CREDIT))
        return own,upper

    def install(self,original_quota_module):
        raise AssertionError('USE_EXPLICIT_SOURCE_BOUND_BINDER')
