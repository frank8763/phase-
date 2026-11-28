"""Explicit future namespace seam; leaves old quota files and DENY entries intact."""
import importlib.util
from pathlib import Path
from .census import ExactCleanupCensus, R, raw_file, sha
BASE=R/'experiments/v2271_joined_initializer_recording_driver/base_quota.py'
GRANTED=BASE.with_name('granted_quota.py')
BASE_SHA='d7c43d78c4b07aa65f9a5254b855329eadd831e4c924515dbb168ae39aeb68b1'
GRANTED_SHA='a304a9ef868c9a5f7f344fe9e085c96c07a34ca086567e13c9e8b46df79991e2'

def bind(output,*,certificate_raw,eligibility_raw):
    assert sha(raw_file(BASE))==BASE_SHA and sha(raw_file(GRANTED))==GRANTED_SHA
    census=ExactCleanupCensus(output,certificate_raw=certificate_raw,eligibility_raw=eligibility_raw)
    spec=importlib.util.spec_from_file_location('v2275_exact_original_granted_quota',GRANTED)
    granted=importlib.util.module_from_spec(spec);spec.loader.exec_module(granted)
    assert Path(granted.base.__file__).resolve()==BASE and sha(raw_file(granted.base.__file__))==BASE_SHA
    # The original class, hold, grant, error, root and task equations are intact.
    granted.base.measure=census.measure
    return granted.EvidenceQuota,census
