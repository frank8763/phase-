"""Read old model bytes, never instantiate; preserve partial ABI knowledge."""
import base64,hashlib,importlib.util,json,os,signal,struct,subprocess,time,zlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert os.sched_getaffinity(0)=={5};signal.alarm(120)
    out=S/'MODEL_ABI_READOUT.json';assert not out.exists();start=time.monotonic()
    sp=importlib.util.spec_from_file_location('V2243_readonly_namespace',R/'experiments/v2241_parent_readonly_transport/namespace.py');ns=importlib.util.module_from_spec(sp);sp.loader.exec_module(ns)
    command=['taskset','-c','5','nice','-n','19',*ns.command(C/'sdk_probe.py')]
    child=subprocess.run(command,cwd=R,capture_output=True,timeout=90)
    assert child.returncode==0 and len(child.stdout)<=524288,'SDK_PROBE_FAILED_OR_WIDE'
    sdk=json.loads(child.stdout)
    model=R/'runs/v2176_sccr_common_plant_component/components/SCCR/actual/physics/scene_model.mjb'
    raw=model.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert digest=='af6f0c393382a255afb35ff1ae0db5256100705c85cc264d25bdc3541966db53'
    header=struct.unpack('<5i',raw[:20]);assert header[0]==54321
    schema_raw=zlib.decompress(base64.b64decode(sdk['schema_zlib_base64']));assert hashlib.sha256(schema_raw).hexdigest()==sdk['schema_sha256']
    schema=json.loads(schema_raw);sizes=None;reason=None
    witnesses=sdk['mjtSize_typedef_witnesses'];typedef=' '.join(v['text']for v in witnesses)
    if sdk['sys_byteorder']!='little'or sdk['stdlib_int_bytes']!=4:reason='HOST_ENDIAN_OR_INT_ABI_UNKNOWN'
    elif schema is None:reason='SDK_SCHEMA_PREPROCESS_UNKNOWN'
    elif header[2]!=len(schema['sizes'])or header[4]!=len(schema['pointers']):reason='SCHEMA_COUNTS_DO_NOT_MATCH_SAVED_BINARY'
    elif header[3]!=3009000 or sdk['version']!='3.9.0':reason='VERSION_INTERPRETATION_NOT_BOUND'
    elif len(witnesses)!=1:reason='MJT_SIZE_TYPEDEF_NOT_UNIQUE'
    else:
        kind='q'if 'int64_t'in typedef and 'uint64_t'not in typedef else'Q'if 'uint64_t'in typedef else None
        if kind is None:reason='MJT_SIZE_WIDTH_SIGN_NOT_BOUND'
        else:sizes=dict(zip(schema['sizes'],struct.unpack('<'+kind*header[2],raw[20:20+8*header[2]])))
    contract=model.with_name('SCENE_MODEL_CONTRACT.json');saved_contract=json.loads(contract.read_bytes());assert saved_contract['model_sha256']==digest and saved_contract['passed']
    result=dict(checks_passed=True,scope='SAVED_BINARY_SCALAR_ABI_READOUT_NOT_NATIVE_LOAD_OR_CONTACT_CAPACITY_PROOF',sdk=sdk,
        saved_model=dict(path=str(model.relative_to(R)),bytes=len(raw),sha256=digest,already_closed_input_not_rearchived=True,header_five_ints=header,prefix96_hex=raw[:96].hex()),
        scalar_section_bound=sizes is not None,scalar_section_reason_unknown=reason,scalar_values=sizes,
        scalar_section_schema_SOURCE_URL='https://raw.githubusercontent.com/google-deepmind/mujoco/3.9.0/src/engine/engine_io.c',
        scalar_section_source_lines='452-495;544-585',
        compiled_geom_array_values_parsed=False,complete_future_contact_cardinality_or_exception_capacity_proven=False,
        native_model_loaded_or_constructed_or_FFI_called=False,old_scene_contract_only_read_not_reaudited=True,
        original_Source_NLP_factory_models_render_policy_physics_replay_scientific_audit_calls=0,
        physical_authorized=False,formal_remaining=48,new_global_credit=0,
        namespace_child_returncode=child.returncode,namespace_stdout_sha256=hashlib.sha256(child.stdout).hexdigest(),namespace_stderr_sha256=hashlib.sha256(child.stderr).hexdigest(),
        source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.suffix in('.py','.md')},
        input_SHA256={str(contract.relative_to(R)):sha(contract),'experiments/v2241_parent_readonly_transport/namespace.py':sha(R/'experiments/v2241_parent_readonly_transport/namespace.py'),'tools/isolate.py':sha(R/'tools/isolate.py')},
        referenced_large_closed_input_SHA256={str(model.relative_to(R)):digest},wall_s=time.monotonic()-start,created_unix=time.time())
    output=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(output)<=24576
    with out.open('xb')as f:f.write(output)
    print(json.dumps(dict(checks_passed=True,scalar_section_bound=sizes is not None,unknown_reason=reason,SDK=sdk['version'],sizes=sdk['scalar_count'],pointers=sdk['pointer_count'],selected=None if sizes is None else{k:sizes.get(k)for k in ['ngeom','nbody','nq','nv','nu','nconmax','narena','nplugin','nflex']},output_bytes=len(output))))
if __name__=='__main__':main()
