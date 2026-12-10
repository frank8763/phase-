"""Reduce only the separate D101 repair after its original-style sealed evidence exists."""
import os
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from experiments.v2907_sccr_direct_pair.qualification import match_mechanism
from experiments.v2907_sccr_direct_pair.sequence import VALID_OUTCOMES, save
from experiments.v2914_q01_entry import contract as c

def main():
    c.need(os.sched_getaffinity(0) == {6} and not sys.flags.optimize, 'independent CPU6')
    c.confirmation()
    c.need(c.read(c.SCOPE/'SOURCE_READBACK.json') == c.source(), 'frozen source receipt')
    drive = c.SCOPE/'drive'
    escrow = c.SCOPE/'ESCROW'
    receipt = c.read(escrow/'REMOTE_CLOSURE.json')
    sealed = escrow/'TERMINAL_READBACK.json'
    old_ids = {row['release_id'] for row in c.read(c.PAIR/'QUALIFICATION_TECHNICAL_HOLD_20261210.json')['arms']}
    c.need(c.read(escrow/'DRAFT_ATTEMPT.json')['tag'] == c.UNIT and receipt['draft'] is True and
           receipt['release_id'] == c.read(escrow/'DRAFT.json')['id'] and receipt['release_id'] not in old_ids
           and receipt['verified_blocks'] > 0 and receipt['verified_members'] > 0 and
           receipt['terminal_sha256'] == c.sha(sealed), 'separate verified draft receipt')
    terminal = c.read(sealed)
    c.need(terminal['assignment_id'] == receipt['assignment_id'] == c.ASSIGNMENT, 'scientific assignment')
    gaps = []
    if terminal['classification'] not in VALID_OUTCOMES:
        gaps.append('no independently complete vehicle tape')
    else:
        physical = c.read(drive/'INDEPENDENT_AUDIT.json')
        pair = c.read(drive/'PAIR_AUDIT.json')
        replay = c.read(drive/'REPLAY.json')
        native = terminal['native']
        prefix = pair.get('paired_prefix') or {}
        policy = pair.get('policy') or {}
        checks = {
            'archived_terminal': c.sha(drive/'RESULT.json') == c.sha(sealed),
            'vehicle_and_full_stop': terminal['independent_audit_complete'] and native['retained_stop_verified']
                and native['vehicle_response'] is not None and native['first_applied_native_tick'] is not None,
            'causal_and_physical': c.read(drive/'CAUSAL_AUDIT.json')['passed'] and physical['passed']
                and physical['independent_process'] and physical['bad_contacts'] == 0 and physical['minimum_clearance_m'] >= .15,
            'complete_replay': replay['passed'] and replay['replay_native'] == physical['actual_native']
                and replay['maximum_qpos_qvel_ctrl_mocap_error'] == 0,
            'journal_and_pair': c.sha(drive/'DECISIONS.jsonl') == terminal['decision_journal_sha256']
                and c.sha(drive/'PAIR_AUDIT.json') == terminal['pair_audit_sha256'] and pair['passed']
                and pair['independent_process'] and c.sha(drive/'MECHANISM.json') == pair['mechanism_sha256'],
            'paired_prefix': prefix.get('prefix_frames') == 441 and prefix.get('prefix_native_ticks') == 2200,
            'paired_actor_inputs': policy.get('independently_rebuilt_186_vectors',0) > 0
                and policy.get('paired_policy_forwards',0) > 0 and policy.get('applied_memory_transitions',0) >= 2,
        }
        old = c.read(c.ANCHOR.parent/'MECHANISM.json')
        new = c.read(drive/'MECHANISM.json')
        checks['shared_departure'] = match_mechanism('D101_static',
            {'RP-CCR': old['decisions'], 'SCCR-CP': new['decisions']})['first_departure_shared']
        gaps.extend(key for key, ok in checks.items() if not ok)
    save(c.PREP/'Q01_QUALIFICATION_RESULT.json',dict(attempt_id=c.ATTEMPT, passed=not gaps, gaps=gaps,
         original_denominator=8, original_slot_2='technical_censor', repair_denominator=1,
         classification=terminal['classification'], archive_sha256=c.sha(escrow/'REMOTE_CLOSURE.json')))

if __name__ == '__main__':
    main()
