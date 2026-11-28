"""Conditional mathematical bound; no native library or original writer calls."""
import collections,hashlib,importlib.util,json,os,signal,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert os.sched_getaffinity(0)=={0};signal.alarm(120)
    target=S/'CONTACT_SERIALIZATION_ENVELOPE.json';assert not target.exists()
    p=S/'COMPILED_GEOM_BYTE_READOUT.json';x=json.loads(p.read_bytes());assert x['checks_passed']and x['explicit_pair_count']==x['nflex']==x['nplugin']==0
    source=R/'experiments/v2233_raw_contact_diagnostics/metadata_bits.py';spec=importlib.util.spec_from_file_location('V2244_unchanged_typed_metadata',source);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    assert sha(source)=='7f6cc1ffe57aba1ca9546ab525354b38e49f352f2c00aa4154cdf7da0eb56b65'
    enabled={i for i in range(x['ngeom'])if x['geom_contype'][i]or x['geom_conaffinity'][i]}
    assert set(x['geom_type_codes'][i]for i in enabled)<={0,2,3,5,6},'NONPRIMITIVE_REQUIRES_OTHER_CASE'
    def maximum(a,b):
        if 2 in(a,b):return 1
        if a==b==6:return 8
        if a==b==3:return 2
        if sorted((a,b))==[3,6]:return 4
        if 0 in(a,b):return{3:2,5:4,6:4}.get(max(a,b),0)
        assert 3 in(a,b)or 5 in(a,b)
        return 5
    pairs=[];same=0
    for i in range(x['ngeom']):
        for j in range(i+1,x['ngeom']):
            if not((x['geom_contype'][i]&x['geom_conaffinity'][j])or(x['geom_contype'][j]&x['geom_conaffinity'][i])):continue
            if x['geom_body_ids'][i]==x['geom_body_ids'][j]:same+=1;continue
            pairs.append((i,j,maximum(x['geom_type_codes'][i],x['geom_type_codes'][j])))
    ceiling=sum(v[2]for v in pairs);assert ceiling==3193 and len(pairs)==880
    row=dict(geom1=51,geom2=52,distance_f64_bits='f'*16,position_f64_bits=['f'*16]*3)
    def serialized(value):return json.dumps(m.encode(value),separators=(',',':'),allow_nan=False).encode()+b'\n'
    one=serialized([row]);empty=serialized([]);increment=len(one)-len(empty)
    record={name:dict(contacts=[row]*ceiling,ncon=ceiling,captured=True)for name in('raw_contact_before','raw_contact_immediate','raw_contact_final')}
    raw=serialized(record);assert m.encode(m.decode(json.loads(raw)))==m.encode(record)
    metadata_cap=192*1024;limited=(metadata_cap-len(serialized({name:dict(contacts=[],ncon=ceiling,captured=True)for name in record})))//(3*increment)
    result=dict(checks_passed=True,scope='CONDITIONAL_SAVED_COMPONENT_MODEL_CONTACT_UPPER_AND_UNCHANGED_JSON_ARITHMETIC_NOT_RUNTIME_QUALIFICATION',same_body_mask_pairs_removed=same,conservatively_retained_pairs=len(pairs),per_pair_ceiling_histogram=dict(collections.Counter(v[2]for v in pairs)),source_conditional_contact_upper=ceiling,previous_loose_upper=x['loose_API_contract_contact_ceiling'],single_row_encoded_increment_bytes=increment,three_buffers_only_encoded_bytes=len(raw),unchanged_metadata_cap=metadata_cap,three_buffers_alone_exceed_current_metadata_cap=len(raw)>metadata_cap,optimistic_equal_contacts_per_buffer_limit_excluding_catalog_exception_and_appended_frames=limited,source_conditional_envelope_certifies_existing_writer_capacity=False,reachable_necessary_storage_lower_bound_or_impossibility_proven=False,per_file_reservation=262144,total_exception_reservation=2097152,normal_codec_layout_or_limits_changed=False,remaining_unproven=['native binary behavior matches tagged source and unchanged collision callbacks','model-specific weld/exclude/geometric reductions and whole failure state coverage','catalog appended-frame and exception repr lengths included in complete envelope','future PSF/PCBF actual model and source identity','whole normal writer and replay independent auditor integration'],original_Source_NLP_model_vehicle_native_replay_scientific_audit_calls=0,physical_authorized=False,formal_remaining=48,common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism_gain=False,new_global_credit=0,source_SHA256={str(v.relative_to(R)):sha(v)for v in C.iterdir()if v.suffix in('.py','.md','.json')},input_SHA256={str(p.relative_to(R)):sha(p),str(source.relative_to(R)):sha(source)},referenced_closed_large_model=x['referenced_large_closed_model_SHA256'],created_unix=time.time())
    payload=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(payload)<=8192
    with target.open('xb')as f:f.write(payload)
    print(json.dumps({k:result[k]for k in ['source_conditional_contact_upper','three_buffers_only_encoded_bytes','unchanged_metadata_cap','optimistic_equal_contacts_per_buffer_limit_excluding_catalog_exception_and_appended_frames','physical_authorized']}))
if __name__=='__main__':main()
