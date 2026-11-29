"""Dormant independent auditor join; never issues scientific source authority."""
import fcntl,hashlib,json,os,stat,threading
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
LOCKS=('runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock')
KEY='independent-fullstate-byte-audit-proof'
PROOF_CAP=4096
RESERVATION=16384  # two4KiB JSON copies plus two original allocation blocks
AUDITOR=R/'experiments/v2271_joined_initializer_recording_driver/audit_component.py'
sha=lambda b:hashlib.sha256(b).hexdigest()

def verify_locks(fds):
    assert type(fds)in (list,tuple)and len(fds)==2 and all(type(fd)is int and fd>=0 for fd in fds),'TWO_LIVE_ORIGINAL_LOCK_DESCRIPTORS_REQUIRED'
    assert len(set(fds))==2,'DUPLICATE_LOCK_DESCRIPTOR'
    identities=[]
    for fd,name in zip(fds,LOCKS):
        p=R/name;expected=p.lstat();actual=os.fstat(fd)
        assert stat.S_ISREG(expected.st_mode)and stat.S_ISREG(actual.st_mode)
        assert not p.is_symlink()and(expected.st_dev,expected.st_ino)==(actual.st_dev,actual.st_ino),'WRONG_ORIGINAL_LOCK_DESCRIPTOR'
        # Reassert the supplied SAME open description, not a second open which
        # would contend with the caller's existing flock even in this process.
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        identities.append(dict(path=name,device=actual.st_dev,inode=actual.st_ino))
    return identities

def reserve_cold(quota):
    assert quota.grant is None and KEY not in quota.holds
    quota.hold(KEY,RESERVATION)

def audit(task,result,source,*,predictive_arrays,quota,save_byte_proof,global_lock_fds):
    assert os.sched_getaffinity(0)=={2},'JOINED_AUDITOR_REQUIRES_CPU2'
    locks=verify_locks(global_lock_fds)
    import context
    lease=context.ACTIVE_EXEC_GUARD
    assert lease is not None and lease.active and lease.owner==(os.getpid(),threading.get_ident()),'ACTIVE_SOURCE_GUARD_REQUIRED'
    assert lease.source==source and callable(save_byte_proof)
    assert quota.holds.get(KEY)==RESERVATION and KEY not in quota.spending,'COLD_BYTE_AUDIT_PROOF_HOLD_REQUIRED'
    paths_to_pin=[Path(__file__),AUDITOR,R/'experiments/v2278_independent_saved_state_byte_auditor/reader.py',R/'experiments/v2278_independent_saved_state_byte_auditor/audit.py']
    paths_to_pin.append(Path(save_byte_proof.__code__.co_filename))
    for p in paths_to_pin:lease.pinned(p)
    from experiments.v2278_independent_saved_state_byte_auditor.reader import file_digest,identity
    from experiments.v2278_independent_saved_state_byte_auditor.audit import audit_records
    out=Path(task['output']).absolute()
    assert out.is_relative_to(R/'runs')and '..'not in out.parts and out==quota.output
    n=result['new_actual_native'];assert type(n)is int and 0<n<=60000
    assert result['fully_recorded_native']==result['own_replay_native']==n
    assert result['model_native_inflight_unknown']is False and result['evidence_saved']is True and result['replay']['passed']is True
    paths=dict(initial=out/'INITIAL_FULL_STATE.npz',nplus1=out/'FULL_STATE_NPLUS1.npz',trace=out/'physics/NATIVE_TRACE.npz')
    before={k:file_digest(p)for k,p in paths.items()}
    checked=audit_records(paths,n)
    assert checked['passed']is True,'INDEPENDENT_FULL_STATE_BYTE_MISMATCH'
    for k,p in paths.items():assert identity(p)=={a:b for a,b in before[k].items()if a!='sha256'},'SAVED_STATE_CHANGED_DURING_AUDIT'
    proof=dict(scope='INDEPENDENT_SAVED_STATE_BYTES_ONLY',native_rows=n,new_native=0,new_replay=0,
      fields=[dict(field=row['field'],initial_equal=row['initial_bitwise_equal'],native_equal=row['all_native_bits_equal'],SHA256=row['trace_SHA256'])for row in checked['fields']],
      input_SHA256={k:v['sha256']for k,v in before.items()},all_bits_equal=True,geometry_causal_policy_controller_NOT_checked=True,
      source_sha256=source[str(Path(__file__).relative_to(R))])
    raw=json.dumps(proof,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
    assert len(raw)<=PROOF_CAP
    # The original quota writer preserves its atomic bounds and OutputBoundary
    # accounting. Explicitly fsync here: its plain atomic fallback only replaces.
    with quota.spend(KEY):save_byte_proof('INDEPENDENT_FULL_STATE_BYTE_AUDIT.json',proof)
    proof_path=out/'INDEPENDENT_FULL_STATE_BYTE_AUDIT.json'
    assert proof_path.is_file()and not proof_path.is_symlink()
    with proof_path.open('rb')as f:os.fsync(f.fileno());actual_raw=f.read()
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    assert len(actual_raw)<=PROOF_CAP and json.loads(actual_raw)==proof,'BYTE_AUDIT_PROOF_READBACK_FAILED'
    quota.release(KEY)
    verify_locks(global_lock_fds)
    full=context.load('V2279_exact_original_scientific_auditor',AUDITOR)
    assert Path(full.audit.__code__.co_filename).resolve()==AUDITOR
    answer=full.audit(task,result,source,predictive_arrays=predictive_arrays)
    # The original scientific answer and original file retain their convention;
    # this additional returned pointer links a separate bounded durable proof.
    return dict(answer,independent_saved_byte_proof=dict(path='INDEPENDENT_FULL_STATE_BYTE_AUDIT.json',sha256=sha(actual_raw),bytes=len(actual_raw),scope=proof['scope']))
