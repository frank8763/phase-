"""New compiled weld/exclusion fields; saved bytes, never native construction."""
import ast,base64,collections,hashlib,importlib.util,json,os,re,signal,struct,subprocess,time,zlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert os.sched_getaffinity(0)=={5};signal.alarm(120)
    out=S/'COMPILED_COLLISION_BOUND.json';assert not out.exists()
    spec=importlib.util.spec_from_file_location('V2245_readonly_namespace',R/'experiments/v2241_parent_readonly_transport/namespace.py');ns=importlib.util.module_from_spec(spec);spec.loader.exec_module(ns)
    q=subprocess.run(['taskset','-c','5','nice','-n','19',*ns.command(C/'binary_probe.py')],cwd=R,capture_output=True,timeout=90)
    assert q.returncode==0 and len(q.stdout)<=65536,'STATIC_ELF_PROBE_FAILED';binary=json.loads(q.stdout)
    paths=[S/'MODEL_ABI_READOUT.json',S/'MODEL_ABI_HEADER_CONSTANTS.json',S/'COMPILED_GEOM_BYTE_READOUT.json',S/'CONTACT_SERIALIZATION_ENVELOPE.json']
    abi,constants,x,previous=[json.loads(p.read_bytes())for p in paths];assert abi['scalar_section_bound']and x['explicit_pair_count']==x['nflex']==x['nplugin']==0
    schema=json.loads(zlib.decompress(base64.b64decode(abi['sdk']['schema_zlib_base64'])));sizes=abi['scalar_values'];model=R/abi['saved_model']['path'];raw=model.read_bytes();assert sha(model)==abi['saved_model']['sha256']
    widths={'char':1,'float':4,'int':4,'mjtBool':1,'mjtByte':1,'mjtNum':8,'mjtSize':8}
    def dimension(text):
        text=re.sub(r'MJ_M\((\w+)\)',lambda m:str(sizes[m[1]]),text);env=dict(sizes,**constants['constants'])
        def number(n):
            if isinstance(n,ast.Constant):assert type(n.value)is int;return n.value
            if isinstance(n,ast.Name):return env[n.id]
            assert isinstance(n,ast.BinOp)and isinstance(n.op,ast.Mult)
            return number(n.left)*number(n.right)
        n=number(ast.parse(text,mode='eval').body);assert n>=0;return n
    layout={};packed=aligned=0
    for kind,name,nr,nc in schema['pointers']:
        n=dimension(nr)*dimension(nc)*widths[kind];layout[name]=(packed,n,kind);packed+=n;aligned+=(-aligned)%64+n
    assert len(layout)==471 and aligned==sizes['nbuffer'];start=len(raw)-packed
    def array(name):
        offset,n,kind=layout[name];assert kind=='int';b=raw[start+offset:start+offset+n];assert len(b)==n
        return list(struct.unpack('<'+'i'*(n//4),b)),hashlib.sha256(b).hexdigest()
    weld,weld_sha=array('body_weldid');excluded,exclude_sha=array('exclude_signature');assert len(weld)==sizes['nbody']and len(excluded)==sizes['nexclude']
    assert all(0<=v<len(weld)for v in weld)and all(weld[v]==v for v in weld)
    exclude_pairs=[(v>>16,v&65535)for v in excluded];assert all(0<=a<b<len(weld)for a,b in exclude_pairs)
    def maximum(a,b):
        if 2 in(a,b):return 1
        if a==b==6:return 8
        if a==b==3:return 2
        if sorted((a,b))==[3,6]:return 4
        if 0 in(a,b):return{3:2,5:4,6:4}.get(max(a,b),0)
        assert 3 in(a,b)or 5 in(a,b)
        return 5
    counts=collections.Counter();weights=collections.Counter();retained=[]
    for i in range(x['ngeom']):
        for j in range(i+1,x['ngeom']):
            if not((x['geom_contype'][i]&x['geom_conaffinity'][j])or(x['geom_contype'][j]&x['geom_conaffinity'][i])):continue
            a,b=x['geom_body_ids'][i],x['geom_body_ids'][j];bound=maximum(x['geom_type_codes'][i],x['geom_type_codes'][j])
            key='same_body'if a==b else'same_weld'if weld[a]==weld[b]else'explicit_exclude'if tuple(sorted((a,b)))in exclude_pairs else'still_retained'
            counts[key]+=1;weights[key]+=bound
            if key=='still_retained':retained.append((i,j,bound))
    assert weights['still_retained']+weights['same_weld']+weights['explicit_exclude']==previous['source_conditional_contact_upper']
    upper=weights['still_retained'];row_bytes=previous['single_row_encoded_increment_bytes'];buffer_component=3*upper*row_bytes
    result=dict(checks_passed=True,scope='STATIC_INSTALLED_ELF_AND_NEW_SAVED_WELD_EXCLUSION_ARRAY_BYTES_NOT_NATIVE_EXECUTION_OR_QUALIFICATION',binary_static_IO=binary,body_weld_ids=weld,excluded_body_pairs=exclude_pairs,array_payload_SHA256=dict(body_weldid=weld_sha,exclude_signature=exclude_sha),pair_counts=dict(counts),conditional_contact_weights=dict(weights),previous_conditional_upper=previous['source_conditional_contact_upper'],tightened_conditional_upper=upper,unchanged_typed_three_buffer_rows_only_bytes=buffer_component,metadata_cap=previous['unchanged_metadata_cap'],sufficient_envelope_fits_metadata=buffer_component<=previous['unchanged_metadata_cap'],native_binary_source_semantic_equivalence_proven=False,reachable_lower_bound_or_all48_impossible=False,model_specific_not_generalized_to_future_PSF_PCBF=True,parent_sleep_spatial_filters_not_used=True,exception_repr_catalog_appended_frame_bounds_unproven=True,full_writer_capacity_or_physical_qualification=False,source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.suffix in('.py','.md','.json')},input_SHA256={str(p.relative_to(R)):sha(p)for p in paths},referenced_large_closed_model=abi['saved_model'],original_Source_NLP_model_vehicle_native_replay_scientific_audit_calls=0,formal_remaining=48,new_global_credit=0,created_unix=time.time())
    data=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(data)<=8192
    with out.open('xb')as f:f.write(data)
    print(json.dumps(dict(upper=upper,pairs=dict(counts),library_sha256=binary['library_sha256'],symbol_present=binary['symbol_present'],output_bytes=len(data),physical_qualified=False)))
if __name__=='__main__':main()
