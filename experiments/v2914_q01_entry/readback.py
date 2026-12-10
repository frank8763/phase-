"""Independent CPU6 readback of the frozen Q01 bridge and public anchor."""
import ast
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from experiments.v2914_q01_entry import capture, contract, dispatch
from experiments.v2907_sccr_direct_pair import actor_peer, sequence
from experiments.v2914_v2907_actor_pipe_repair.actor_peer import ActorPeer

def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    with path.open('rb') as stream:
        digest=hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024*1024),b''):
            digest.update(chunk)
    return digest.hexdigest()

def check():
    assert not sys.flags.optimize and os.sched_getaffinity(0) == {6}
    here=ROOT/'experiments/v2914_q01_entry'
    prep=ROOT/'runs/v2914_q01_entry'
    orig=ROOT/'experiments/v2907_sccr_direct_pair'
    pair=ROOT/'runs/v2907_sccr_direct_pair'
    scope=ROOT/'runs/v2907_sccr_direct_pair_arm_repair_v2914_q01'
    freeze=read(prep/'FREEZE.json')
    receipt=read(prep/'REMOTE_SOURCE.json')
    original=read(pair/'SOURCE_READBACK.json')['files']
    assert len(original)==1493 and sha(pair/'SOURCE_READBACK.json')=='6ce75c8044c610be9d0e25551d3b2361487f44a98e54877c9abd1a7d0ee8380c'
    assert set(receipt['files'])==set(freeze['published']) and all(sha(ROOT/n)==v for n,v in receipt['files'].items())
    assert all(sha(ROOT/n)==v for n,v in (*original.items(),*freeze['additional'].items()))
    assert scope==contract.SCOPE and not scope.exists() and not scope.is_symlink()
    assert (ROOT/'REVIEW_PENDING').is_file()
    assignment='D101_static__SCCR-CP'
    arms=[ROOT/f'runs/v2907_sccr_direct_pair_arm_{i:04d}' for i in (1,2)]
    oldtags=[read(a/'ESCROW/DRAFT_ATTEMPT.json')['tag'] for a in arms]
    hold=read(pair/'QUALIFICATION_TECHNICAL_HOLD_20261210.json')
    assert [a['release_id'] for a in hold['arms']]==[476002008,476002244]
    assert [read(a/'ESCROW/REMOTE_CLOSURE.json')['release_id'] for a in arms]==[476002008,476002244]
    assert read(arms[1]/'ESCROW/TERMINAL_READBACK.json')['classification']=='technical_censor'
    assert all(sha(ROOT/k)==v for a in hold['arms'] for k,v in a['sha256'].items())
    anchor=arms[0]/'drive/vehicle'
    anchor_inputs=[anchor/n for n in ('INITIAL_STATE.npz','NATIVE_TRACE.npz','CONTACTS.json.gz','SENSORS.json.gz')]
    anchor_inputs += [anchor.parent/n for n in ('SHARED_SENSORS.zip','PAIR_AUDIT.json','MECHANISM.json')]
    archive=prep/'ANCHOR_ARCHIVE_INDEX.json'
    assert sha(archive)==read(arms[0]/'ESCROW/REMOTE_CLOSURE.json')['index_sha256']
    indexed={m['name']:m['sha256'] for m in read(archive)['members']}
    for p in anchor_inputs:
        key=str(p.relative_to(ROOT))
        assert indexed[key]==sha(p)==freeze['additional'][key]
    repair=ROOT/'experiments/v2914_v2907_actor_pipe_repair'
    own=set(here.glob('*.py'))|{here/'PROTOCOL.md',repair/'actor_peer.py',repair/'RECOVERY_ADDENDUM.md',
        ROOT/'runs/v2914_v2907_actor_pipe_repair/ISOLATED_READBACK.json',prep/'ARM_TEMPLATE.json',archive}
    old_receipts={ROOT/n for a in hold['arms'] for n in a['sha256']}
    members=own|old_receipts|set(anchor_inputs)|{pair/'SOURCE_READBACK.json',
        pair/'QUALIFICATION_TECHNICAL_HOLD_20261210.json',pair/'D101_static_QUALIFICATION_WINDOW.json'}
    assert set(freeze['additional'])=={str(p.relative_to(ROOT)) for p in members}
    assert set(freeze['published'])=={str(p.relative_to(ROOT)) for p in own|{prep/'FREEZE.json'}}
    budget_end=datetime.fromisoformat(read(pair/'D101_static_QUALIFICATION_WINDOW.json')['cutoff_utc'])
    latest=budget_end-timedelta(seconds=3000)
    assert contract.LATEST==latest and contract.CUTOFF==budget_end
    tag='phase-v2914-q01-d101-static-sccr-cp'
    assert tag==contract.UNIT==freeze['archive_tag'] and tag not in oldtags
    arm=read(prep/'ARM_TEMPLATE.json')
    assert arm==dict(read(arms[1]/'ARM.json'),ordinal=9,attempt_id='V2914-Q01')
    assert arm['prefix_anchor']==str(anchor.relative_to(ROOT))
    claim=dict(assignment_id=assignment,split='qualification',unit=tag,ordinal=9,cpu2_cap_seconds=2400,
               wall_start_utc=latest.isoformat(),layout_cutoff_utc=budget_end.isoformat())
    contract.validate_claim(scope,arm,claim,latest)
    cases=[(a,arm,claim,latest) for a in arms]
    cases += [(scope,dict(arm,prefix_anchor='wrong'),claim,latest),(scope,arm,dict(claim,unit=oldtags[1]),latest),
              (scope,arm,dict(claim,ordinal=2),latest),(scope,arm,dict(claim,assignment_id='D202_static__SCCR-CP'),latest),
              (scope,arm,dict(claim,wall_start_utc=(latest+timedelta(microseconds=1)).isoformat()),latest+timedelta(microseconds=1)),
              (scope,arm,claim,latest+timedelta(seconds=2400))]
    for case in cases:
        try:
            contract.validate_claim(*case)
        except ValueError:
            continue
        raise AssertionError('invalid claim accepted')
    pinned=contract.source()
    assert set(pinned['files']) == set(original)|set(freeze['additional'])|{str((scope/'ARM.json').relative_to(ROOT))}
    for p in [here/n for n in ('capture.py','dispatch.py','qualification.py','contract.py','freeze.py','readback.py')]:
        assert str(p.relative_to(ROOT)) in receipt['files']
    assert capture.HERE==orig and capture.PAIR==pair and capture.admit is contract.admit
    assert ActorPeer.__bases__==(actor_peer.ActorPeer,)
    old=(orig/'capture.py').read_text()
    expected='from experiments.v2907_sccr_direct_pair.actor_peer import RemoteActor\n    from experiments.v2914_v2907_actor_pipe_repair.actor_peer import ActorPeer'
    old=old.replace('from experiments.v2907_sccr_direct_pair.actor_peer import ActorPeer, RemoteActor',expected)
    def functions(s):
        return {n.name:ast.dump(n) for n in ast.parse(s).body if isinstance(n,ast.FunctionDef)}
    frozen=functions(old)
    del frozen['admit']
    assert functions((here/'capture.py').read_text())==frozen
    command_literal='str(HERE / "actor_peer.py")'
    assert command_literal in (here/'capture.py').read_text()
    assert scope.name.startswith('v2907_sccr_direct_pair_arm_')
    assert 'scope.name.startswith("v2907_sccr_direct_pair_arm_")' in (orig/'actor_peer.py').read_text()
    assert 'scope.name.startswith("v2907_sccr_direct_pair_arm_")' in (orig/'draft_archive.py').read_text()
    assert (orig/'actor_peer.py').resolve()==capture.HERE/'actor_peer.py'
    assert (orig/'causal_audit.py').resolve()==capture.HERE/'causal_audit.py'
    linked=read(ROOT/'runs/v2914_v2907_actor_pipe_repair/ISOLATED_READBACK.json')
    assert linked['status']=='PHASE_ISOLATED_SOFTWARE_STARTUP_PASSED'
    assert sha(repair/'actor_peer.py')=='fe5f493394b28a8ede3fc0d13bbe1ec946475a5d76492d56e6c13b91adf74421'
    assert sha(orig/'actor_peer.py')=='41ca859f11a9f17be3aa604609bfc095eaec2a0f45f090aa4fb677235a516836'
    assert capture.LOCKS == (ROOT/'runs/v1643_formal_parent_metadata/OWNER.lock', ROOT/'runs/v648_static_unknown/execution.lock')
    base,_=sequence.transport()
    cmd=dispatch.service_command(base)
    assert cmd[:4]==[str(ROOT/'experiments/phase_cpu_partition/launch.sh'),'2',tag,'2400s']
    assert cmd[-3:]==[str(ROOT/'run_phase.sh'),str(here/'capture.py'),str(scope)]
    # Evaluate real zero-model task reconstruction, including the frozen reference geometry.
    layout,task,body,ref=capture.RegisteredInputs().bind('D101_static','SCCR-CP')
    assert task['layout_id']=='D101' and task['method']=='SCCR-CP' and len(body)==2001
    assert ref==read(arms[0]/'drive/SOURCE_MANIFEST.json')['public_reference_sha256']
    assert arm['heldout_result_sha256']==sequence.bind_final()
    assert not (prep/'EXECUTION_CONFIRMATION.json').exists()
    try:
        contract.confirmation()
    except FileNotFoundError:
        pass
    else:
        raise AssertionError('authorization improperly enabled')
    return dict(passed=True,checked_utc=datetime.now(timezone.utc).isoformat(),independent_cpu=6,
                freeze_sha256=sha(prep/'FREEZE.json'),remote_receipt_sha256=sha(prep/'REMOTE_SOURCE.json'),
                remote_commit=receipt['commit'],inherited=len(original),additional_bindings=len(freeze['additional']),
                published_files=len(receipt['files']),archived_anchor_files=len(anchor_inputs),negative_claim_cases=len(cases),
                reference_sha256=ref,original_denominator=8,repair_denominator=1,latest_start_utc=latest.isoformat(),
                new_actor_calls=0,new_vehicle_steps=0,new_claims=0,vehicle_qualification_passed=False)

if __name__=='__main__':
    result=check()
    with (ROOT/'runs/v2914_q01_entry/INDEPENDENT_READBACK.json').open('x') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
