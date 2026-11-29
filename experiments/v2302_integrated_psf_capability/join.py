"""Unadmitted PSF transforms."""
from pathlib import Path

R = Path(__file__).resolve().parents[2]
BASE = R / 'experiments/v2271_joined_initializer_recording_driver'
SPARSE = R / 'experiments/v2282_sparse_execution_binding'
HERE = Path(__file__).resolve().parent
MAX_NORMAL = 500
MAX_ACTUAL = 2900





def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('INTEGRATION_SOURCE_SEAM_CHANGED:' + old[:80])
    return text.replace(old, new)


def derived_driver():
    from experiments.v2286_applied_journal_reservation.journal import driver_source
    raw = (SPARSE / 'driver.py').read_bytes()
    text = driver_source(raw, 'v2286_applied_journal_reservation').decode()
    text = replace_once(
        text,
        'from experiments.v2271_joined_initializer_recording_driver.driver_binding import RecordingGate, plan',
        'from experiments.v2302_integrated_psf_capability.lifecycle import RecordingGate, plan')
    text = replace_once(text, 'from assembly import require_driver_entry',
                        'from experiments.v2302_integrated_psf_capability.assembly import require_driver_entry')
    text = replace_once(text, 'from assembly import make_quota,reserve_independent_audit',
                        'from experiments.v2302_integrated_psf_capability.assembly import make_quota,reserve_independent_audit')
    text = replace_once(text, 'from assembly import physical_binding',
                        'from experiments.v2302_integrated_psf_capability.assembly import physical_binding')
    text = replace_once(text, 'from assembly import independent_audit',
                        'from experiments.v2302_integrated_psf_capability.assembly import independent_audit')
    old = "    result.update(full_fresh_t0_navigation=True,current_interface_component=False,final_stop_executed=True,whole_navigation_passed=True,actual_original_goal_reached=True,exposed_development_not_independent_benchmark=True,common_prospective_task=False)"
    new = "    result.update(full_fresh_t0_navigation=False,current_interface_component=True,final_stop_executed=True,whole_navigation_passed=False,actual_original_goal_reached=False,exposed_development_not_independent_benchmark=True,common_prospective_task=False,short_capability_not_formal=True)"
    text = replace_once(text, old, new)
    text = replace_once(text, '      gate.allow_original_replay(counted,actual)',
                        '      from experiments.v2302_integrated_psf_capability.runtime_domain import validate\n'
                        '      import context,sys\n'
                        "      validate(sys.modules['numpy'],sys.modules['mujoco'],context.ACTIVE_EXEC_GUARD)\n"
                        '      gate.allow_original_replay(counted,actual)')
    text = replace_once(
        text,
        "resources=load('v1639_evidence_stage_resources',C/'resources.py');resources.reserve_terminal(quota)",
        "resources=load('v1639_evidence_stage_resources',C/'resources.py')\n"
        " from experiments.v2302_integrated_psf_capability.terminal_budget import reserve_terminal\n"
        " reserve_terminal(quota)")
    return text.encode()


def derived_navigation():
    text = (BASE / 'navigation.py').read_text()
    text = replace_once(text, 'MAX_QUERIES=11520;MAX_PLANS=12;MAX_SEGMENT_STOPS=12',
                        'MAX_QUERIES=100;MAX_PLANS=1;MAX_SEGMENT_STOPS=1')
    text = replace_once(
        text,
        "   if client is None:client=load('FILTER_persistent_CPU6_client',C/'native_client.py').Client(save,frame);answer=client.query()",
        "   if client is None:\n"
        "    from experiments.v2302_integrated_psf_capability.peer import Client\n"
        "    client=Client(save,frame);answer=client.query()")
    old = "  raise AssertionError('FILTER_CURRENT_QUERY_LIMIT_BEFORE_ORIGINAL_GOAL')"
    new = (
        "  assert queries==100 and normal==500 and v.count==500,'SHORT_CAPABILITY_EXACT_PREFIX'\n"
        "  acquire();stopped(False)\n"
        "  return dict(passed=True,component_complete_original_stop=True,"
        "whole_goal_with_original_stop=False,actual_original_goal_reached=False,"
        "whole_navigation_passed=False,short_capability_not_formal=True,"
        "complete_zero_stop_native=2200,actual_native=v.count,normal_native=normal,"
        "native_optimizer_queries=queries,segment_stops=stops,formal_trial=False,"
        "exposed_development=True)"
    )
    text = replace_once(text, old, new)
    text = replace_once(text, '   if endpoint(receipt[\'packet\'],selected):',
                        "   if endpoint(receipt['packet'],selected):\n"
                        "    raise AssertionError('SHORT_CAPABILITY_EARLY_ROUTE_ENDPOINT')")
    return text.encode()

def compile_all():
    from experiments.v2302_integrated_psf_capability.lifecycle import compile_all as compile_lifecycle
    return compile_lifecycle()
