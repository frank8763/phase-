"""Original quota equations with current immutable census, no credit recount."""
from context import R,C,O,load
base=load('v2252_original_held_quota',C/'base_quota.py')
grant=load('v2252_original_granted_quota',C/'granted_quota.py')
from experiments.v2242_current_census_binding.census import CurrentCensus
census=CurrentCensus(O/'actual')
base.measure=census.measure
grant.base.measure=census.measure
EvidenceQuota=grant.EvidenceQuota
