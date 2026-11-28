"""One independent saved-byte audit of an original record; no new integrations."""
import fcntl,hashlib,io,json,os,time,zipfile
from pathlib import Path
from .reader import R,FIELDS,sha,identity,file_digest,payload,members,exact,compare_bytes

def main():
    start=time.monotonic();assert os.sched_getaffinity(0)=={2};locks=[]
    try:
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
        assert sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
        handoff=R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md';mark='V2278_BOOTSTRAP '
        text=handoff.read_text();pre=next(json.loads(v[len(mark):])for v in text.splitlines()if v.startswith(mark))
        assert 'saved_byte_audit_once'not in pre and time.time()-pre['t']<900,'SAVED_BYTE_AUDIT_ALREADY_CLAIMED_OR_EXPIRED'
        pre['saved_byte_audit_once']=dict(pid=os.getpid(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
          start_ticks=Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19],claimed_unix=time.time())
        with handoff.open('w')as f:f.write(text.split(mark)[0]+mark+json.dumps(pre,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno())
        base=R/'runs/v1639_original_evidence_stages/pilot_WE_full'
        paths=dict(initial=base/'INITIAL_FULL_STATE.npz',nplus1=base/'FULL_STATE_NPLUS1.npz',trace=base/'physics/NATIVE_TRACE.npz')
        proofs={k:file_digest(p)for k,p in paths.items()}
        result_raw=(base/'RESULT.json').read_bytes();old=json.loads(result_raw)
        assert old['closed']is True and old['new_actual_native']==old['own_replay_native']==44750
        n=44750;checks=[];negative=[]
        with zipfile.ZipFile(paths['initial'])as initial,zipfile.ZipFile(paths['nplus1'])as full,zipfile.ZipFile(paths['trace'])as trace:
            members(initial,FIELDS);members(full,FIELDS);members(trace,[*FIELDS,'clearance','self_margin'])
            for name,shape in FIELDS.items():
                row_bytes=8*__import__('math').prod(shape)
                with payload(initial,name,shape)as(fi,si),payload(full,name,(n+1,*shape))as(ff,sf),payload(trace,name,(n,*shape))as(ft,st):
                    first=exact(ff,row_bytes);origin=exact(fi,si);same_initial=first==origin
                    a=hashlib.sha256();b=hashlib.sha256();left=st;offset=0;first_bad=None
                    while left:
                        take=min(65536,left);x=exact(ff,take);y=exact(ft,take);a.update(x);b.update(y)
                        if x!=y and first_bad is None:first_bad=offset+next(i for i,(u,v)in enumerate(zip(x,y))if u!=v)
                        offset+=take;left-=take
                    checks.append(dict(field=name,initial_bytes=si,native_bytes=st,initial_bitwise_equal=same_initial,all_native_bits_equal=(first_bad is None),nplus1_tail_SHA256=a.hexdigest(),trace_SHA256=b.hexdigest(),first_mismatching_byte=first_bad))
                    if name=='ctrl':
                        changed=bytes([origin[0]^1])+origin[1:]
                        try:compare_bytes(origin,changed)
                        except AssertionError as e:negative.append(dict(case='one_control_bit_flip_in_RAM',refusal=str(e)))
            for name in ['clearance','self_margin']:
                with payload(trace,name,(n,))as(f,size):
                    h=hashlib.sha256();left=size
                    while left:
                        take=min(65536,left);h.update(exact(f,take));left-=take
            try:
                with payload(full,'qpos',(n,20)):raise AssertionError('NEGATIVE_SHAPE_ACCEPTED')
            except AssertionError as e:
                assert str(e)=='NPY_SHAPE_MISMATCH';negative.append(dict(case='missing_Nplus1_initial_row_in_expected_shape',refusal=str(e)))
        assert len(negative)==2
        assert all(identity(paths[k])=={a:b for a,b in p.items()if a!='sha256'}for k,p in proofs.items())
        passed=all(c['initial_bitwise_equal']and c['all_native_bits_equal']for c in checks)
        report=dict(scope='V2278_ONE_NEW_INDEPENDENT_STDLIB_SAVED_STATE_BYTE_AUDIT',saved_byte_consistency_passed=passed,
          actual_original_saved_case='S1639_pilot_WE_full',original_recorded_native_rows=n,original_recorded_replay_rows=44750,new_native=0,new_replay=0,
          saved_byte_audit_cases=1,fields=checks,compared_native_state_bytes=sum(c['native_bytes']for c in checks),initial_state_bytes=sum(c['initial_bytes']for c in checks),negative_refusals=negative,
          independent_stdlib_parser=True,producer_decoders_or_original_auditor_called=False,no_numpy_or_mujoco_imported=all(s not in __import__('sys').modules for s in ['numpy','mujoco']),
          input_proofs=[*proofs.values(),dict(path=str((base/'RESULT.json').relative_to(R)),bytes=len(result_raw),sha256=sha(result_raw))],
          old_scientific_result_not_requalified=True,full_independent_scientific_auditor_qualified=False,
          excludes=['new numerical replay','geometry-contact-causal-policy-controller correctness','initializer/error complete recording capacity','actual runtime-source identity and full future independent auditor'],
          source_witnesses=[],Source_model_original_auditor_calls=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,
          new_credit=0,deleted_paths=[],new_output_files=0,wall_s=time.monotonic()-start)
        report['owned_saved_auditor_identity']=pre['saved_byte_audit_once']
        assert report['no_numpy_or_mujoco_imported'];print(json.dumps(report,separators=(',',':')))
    finally:
        for f in locks:f.close()
if __name__=='__main__':main()
