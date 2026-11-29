"""Use the six actual V2283 deletions in the original task and root quota.

The caller supplies restored bytes pinned by the next source registration.
The live handoff is mutable and is never used as a credit certificate.
"""
import importlib.util
import json
from pathlib import Path

from experiments.v2242_current_census_binding.census import R, raw_file, sha
from experiments.v2275_exact_cleanup_credit_census.binding import (
    BASE, BASE_SHA, GRANTED, GRANTED_SHA,
)
from experiments.v2275_exact_cleanup_credit_census.census import (
    CREDIT as PRIOR_TRANSPORT_CREDIT,
    ExactCleanupCensus as PriorCensus,
    NEW_UPPER as PRIOR_UPPER,
    PATHS as PRIOR_TRANSPORT_PATHS,
    identity,
)

CERT_SHA = '86604b08e81fcc7767f94b18abc01b7ac4293e82e708b519f04bb2d99f86143e'
ELIGIBILITY_SHA = 'e0b8f0944cd2a1e4fd603309cf4f78024e91e274643741108e24cfcbfa192796'
CREDIT = 88276992
UPPER = 15011893248
TARGETS = (
    'runs/v1626_explicit_intervention_binding/pilot_WE_full/WEST_EAST_STATIC_SOURCE.json',
    'runs/v1632_original_pilot_resources/pilot_WE_full/WEST_EAST_STATIC_SOURCE.json',
    'runs/v1636_cached_original_runtime/pilot_WE_full/WEST_EAST_STATIC_SOURCE.json',
    'runs/v1810_rpccr_common_phase/actual/WEST_EAST_STATIC_SOURCE.json',
    'runs/v1859_evening_complete_inputs/rounds/common_03__RPCCR/actual/WEST_EAST_STATIC_SOURCE.json',
    'runs/v1859_evening_complete_inputs/rounds/common_04__RPCCR/actual/WEST_EAST_STATIC_SOURCE.json',
)


class MeasuredCreditCensus(PriorCensus):
    """Recheck the six absences and both retained static-input anchors."""

    def __init__(self, output, *, certificate_raw, eligibility_raw, prior_certificate_raw, prior_eligibility_raw):
        assert type(certificate_raw) is bytes and sha(certificate_raw) == CERT_SHA
        assert type(eligibility_raw) is bytes and sha(eligibility_raw) == ELIGIBILITY_SHA
        certificate = json.loads(certificate_raw.splitlines()[2])
        assert certificate['state'] == 'CLOSED_SIX_INDEPENDENTLY_REMOTE_VERIFIED_STATIC_DUPLICATES_EXACTLY_DELETED'
        assert certificate['claims'] == 'SCPRAID0D1D2D3D4D5'
        assert certificate['every_new_remote_block_member_whole_index_SHA'] is True
        assert certificate['six_old_every_block_member_whole_index_SHA'] is True
        assert certificate['eligibility_raw_SHA256'] == ELIGIBILITY_SHA
        assert tuple(certificate['exact_deleted_paths']) == TARGETS
        assert certificate['parent_all_prior_evidence_upper'] == PRIOR_UPPER
        assert certificate['new_all_prior_evidence_upper'] == UPPER
        assert certificate['new_unique_credit_bytes'] == CREDIT
        assert certificate['original_baseline'] == 14873092096
        assert certificate['all_old_credits_and_caps_unchanged'] is True
        evidence = json.loads(eligibility_raw)
        assert evidence['passed'] is True and evidence['delete_eligible'] is True
        exact_rows = [item['identity'] for item in evidence['identities']]
        assert tuple(row['path'] for row in exact_rows) == TARGETS
        assert len({(row['device'], row['inode']) for row in exact_rows}) == len(TARGETS)
        assert all(row['nlink'] == 1 for row in exact_rows)
        assert sum(row['allocated'] for row in exact_rows) == CREDIT
        self.static_anchors = tuple(evidence['retained_anchors'])
        assert len(self.static_anchors) == 2
        assert [row['path'] for row in self.static_anchors] == certificate['retained_anchor_paths']

        # Parent binding restores and applies only the previous transport credit.
        super().__init__(output, certificate_raw=prior_certificate_raw, eligibility_raw=prior_eligibility_raw)
        assert not set(TARGETS).intersection((*self.old_deleted, *PRIOR_TRANSPORT_PATHS))
        assert self.new_upper == PRIOR_UPPER
        self.new_upper = PRIOR_UPPER - CREDIT
        assert self.new_upper == UPPER

    def revalidate_credit(self):
        super().revalidate_credit()
        for name in TARGETS:
            try:
                (R/name).lstat()
            except FileNotFoundError:
                continue
            raise AssertionError('V2283_CREDITED_PATH_REAPPEARED:'+name)
        for row in self.static_anchors:
            assert identity(row['path']) == row, 'V2283_RETAINED_STATIC_ANCHOR_CHANGED:'+row['path']

    def measure(self, output, limits):
        # Parent computes max(inherited upper + fixed allowances + own, actual
        # allocation). The verified credit never subtracts from either measured
        # allocation or a previously selected maximum.
        own, charged = super().measure(output, limits)
        snapshot = self.snapshots[-1]
        assert snapshot.pop('applied_unique_credit') == PRIOR_TRANSPORT_CREDIT
        snapshot['prior_transport_credit'] = PRIOR_TRANSPORT_CREDIT
        snapshot['v2283_unique_static_credit'] = CREDIT
        return own, charged


def bind(output, *, certificate_raw, eligibility_raw, prior_certificate_raw, prior_eligibility_raw):
    """Bind the original unchanged quota class to one new exact census."""
    census = MeasuredCreditCensus(
        output, certificate_raw=certificate_raw, eligibility_raw=eligibility_raw,
        prior_certificate_raw=prior_certificate_raw, prior_eligibility_raw=prior_eligibility_raw,
    )
    assert sha(raw_file(BASE)) == BASE_SHA and sha(raw_file(GRANTED)) == GRANTED_SHA
    spec = importlib.util.spec_from_file_location('v2285_exact_original_granted_quota', GRANTED)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert Path(module.base.__file__).resolve() == BASE
    assert sha(raw_file(module.base.__file__)) == BASE_SHA
    module.base.measure = census.measure
    return module.EvidenceQuota, census
