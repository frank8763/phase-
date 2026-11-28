"""Restore already closed synthetic IO bytes in RAM; no writer/physics rerun."""
import copy,gzip,hashlib,io,json,os,signal,struct,subprocess,tarfile,time,urllib.request,urllib.error
from pathlib import Path
from artifact_reader import verify,state,typed,sha
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
OUT=S/'DIAGNOSTIC_ARTIFACT_JOIN.json'

def enc(v):
    if type(v)is float:return ['F64',struct.pack('>d',v).hex()]
    if type(v)in(tuple,list):return ['TUPLE'if type(v)is tuple else'LIST',[enc(x)for x in v]]
    if type(v)is dict:return ['DICT',[[k,enc(x)]for k,x in v.items()]]
    return ['VALUE',v]
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,*args):
        nxt=super().redirect_request(req,*args)
        if nxt is not None:nxt.remove_header('Authorization')
        return nxt

def run():
    assert os.sched_getaffinity(0)=={5}and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('SAVED_READER120S')));signal.alarm(120)
    proof_path=S/'V2234_STORAGE_BARRIER_CHECKPOINT.json';proof=json.loads(proof_path.read_bytes())
    token=subprocess.check_output([str(R/'tools/phase_storage_20261107/vendor/gh'),'auth','token'],stderr=subprocess.PIPE,timeout=10).decode().strip()
    fetched=[];reads=[]
    for row in proof['assets']:
        request=urllib.request.Request('https://api.github.com/repos/frank8763/phase-/releases/assets/'+str(row['id']),headers={'User-Agent':'Phase-saved-reader','Accept':'application/octet-stream','Authorization':'Bearer '+token})
        for attempt in range(3):
            try:
                with urllib.request.build_opener(Redirect()).open(request,timeout=30)as response:raw=response.read(2097153)
                break
            except urllib.error.URLError as error:
                reads.append(dict(asset=row['id'],attempt=attempt+1,error=repr(error)));assert 'EOF'in str(error)
        else:raise AssertionError('FINITE_READ_EXHAUSTED')
        assert len(raw)==row['bytes']and sha(raw)==row['sha256'];fetched.append(raw)
    archive,indexraw=fetched;index=json.loads(indexraw);store={}
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz')as tar:
        members=tar.getmembers();assert all(m.isfile()for m in members)
        assert len(members)==len(index['files'])and len({m.name for m in members})==len(members)
        for m,row in zip(members,index['files']):
            b=tar.extractfile(m).read();assert m.name==row['path']and len(b)==row['bytes']and sha(b)==row['sha256'];store[m.name]=b
    report_path='runs/v2152_weekend_research_program/CONTACT_WRITER_JOIN_FILESYSTEM.json'
    assert store[report_path]==(R/report_path).read_bytes();report=json.loads(store[report_path])
    results=[];negatives=[]
    for profile in report['profiles']:
        receipt=profile['receipt'];files={}
        for name,h in receipt['file_SHA256'].items():
            rel=str(Path(name).relative_to(R));assert sha(store[rel])==h;files[name]=store[rel]
        original=(R/profile['original_input']).read_bytes();assert sha(original)==profile['original_input_sha256']
        shapes={k:v['shape']for k,v in state(original).items()}
        answer=verify(receipt,files,expected_shapes=shapes);results.append(answer)
        def reject(label,r,f,**kw):
            try:verify(r,f,expected_shapes=shapes,**kw)
            except (AssertionError,ValueError,KeyError):negatives.append(label)
            else:raise AssertionError('NEGATIVE_ACCEPTED:'+label)
        bad=dict(files);bad.pop(next(k for k in files if k.endswith('.npz')));reject('missing_state_file',receipt,bad)
        bad=dict(files);key=next(k for k in files if k.endswith('.npz'));bad[key]=bad[key][:-1]+bytes([bad[key][-1]^1]);reject('corrupt_state_digest',receipt,bad)
        def changed(label,field,value,**kw):
            rr=copy.deepcopy(receipt);ff=dict(files);m=typed(json.loads(ff[rr['metadata_path']]));m[field]=value
            b=json.dumps(enc(m),separators=(',',':'),allow_nan=False).encode()+b'\n';ff[rr['metadata_path']]=b;rr['file_SHA256'][rr['metadata_path']]=sha(b)
            reject(label,rr,ff,**kw)
        changed('count_consistency_lie','count_consistent_with_known_return',True)
        changed('fabricated_row_flag','canonical_row_appended',True)
        changed('sticky_stop_removed','sticky_native_block_after_step_exception',False)
        changed('invented_missing_partition','missing_state_names',[]if answer['missing_state_names']else['after_state'])
        # A genuine row join additionally needs an independently supplied exact
        # canonical state. Make this explicit synthetic variant, never relabel
        # the restored original gapped prefix as canonical.
        rr=copy.deepcopy(receipt);ff=dict(files);m=typed(json.loads(ff[rr['metadata_path']]))
        m.update(native_status='RETURNED',count_after=m['count_before']+1,count_consistent_with_known_return=True,canonical_rows_after=m['canonical_rows_before']+1,canonical_row_appended=True)
        rr['native_status']='RETURNED';b=json.dumps(enc(m),separators=(',',':'),allow_nan=False).encode()+b'\n';ff[rr['metadata_path']]=b;rr['file_SHA256'][rr['metadata_path']]=sha(b)
        # Unknown profile lacks immediate, which is permitted for a returned
        # native followed by a snapshot-copy failure. No state is invented.
        reject('unbound_appended_canonical_row',rr,ff)
        reject('wrong_appended_canonical_state',rr,ff,canonical_last={})
        prefix=rr['metadata_path'].rsplit('_RECORD.json',1)[0]
        joined=verify(rr,ff,expected_shapes=shapes,canonical_last=state(ff[prefix+'_after_state.npz']))
        assert joined['canonical_row_delta']==1 and not joined['native_continuation_authorized']
    assert results[0]['known_returned_gapped_prefix']and results[1]['integration_count_unknown']
    result=dict(checks_passed=True,scope='INDEPENDENT_SAVED_SYNTHETIC_IO_ARTIFACT_READER_NOT_ORIGINAL_PHYSICAL_AUDIT',restored_remote_members=len(store),restored_archive_SHA256=sha(archive),restored_index_SHA256=sha(indexraw),remote_read_errors=reads,profiles=results,negative_count=len(negatives),negative_labels=negatives,explicit_synthetic_exact_canonical_join_positives=2,old_writer_controller_model_Source_physics_replay_scientific_audit_calls=0,formal_unexecuted=48,physical_authorized=False,new_global_credit=0,RAM_only_restore_no_disk_duplicate=True,source_SHA256={str(p.relative_to(R)):sha(p.read_bytes())for p in C.iterdir()if p.suffix in('.py','.md')},input_SHA256={str(p.relative_to(R)):sha(p.read_bytes())for p in [proof_path,R/report_path,*[R/x['original_input']for x in report['profiles']]]},created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=16384
    with OUT.open('xb')as f:f.write(raw)
    print(json.dumps(dict(checks_passed=True,profiles=2,negatives=len(negatives),remote_members=len(store))))
if __name__=='__main__':run()
