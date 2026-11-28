"""Materialize real local modules; no old owner, qualifier or numerical main runs."""
import hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
PSF=R/'experiments/v2151_psf_wrapper_identity_binding'
PCBF=R/'experiments/v2162_pcbf_conditioned_current100'
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    assert not(C/'ASSEMBLY.json').exists()
    unchanged='common geometry kinematics oracle request filter nominal observation response runtime_binding resources history_binding capture work evidence_service compact_json metadata_pack granted_quota base_quota serialization channel error_stop audit_budget cpu_policy resource_policy native_namespace'.split()
    # serialization is the conditioned worker's lossless numerical reply serializer.
    rows=[]
    def write(name,source,replacements=()):
        raw=source.read_bytes();text=raw.decode();edits=[]
        for old,new,count in replacements:
            assert text.count(old)==count,(name,old,text.count(old),count)
            text=text.replace(old,new);edits.append(dict(old=old,new=new,count=count))
        p=C/(name+'.py');assert not p.exists();p.write_text(text)
        rows.append(dict(path=str(p.relative_to(R)),source=str(source.relative_to(R)),original_sha256=sha(raw),materialized_sha256=sha(p.read_bytes()),edits=edits))
    for name in unchanged:
        write(name,(PCBF if name in {'serialization','filter'} else PSF)/(name+'.py'))
    write('generic_audit',PSF/'generic_audit.py', [( (PSF/'generic_audit.py').read_text().split('\ndef audit(task,result,source):')[1], '', 1), ('\ndef audit(task,result,source):', '', 1)])
    write('exception_context',R/'experiments/v2249_active_exception_context/exception_context.py')
    write('scaled',PCBF/'scaled.py')
    write('proposal_gate',PCBF/'proposal_gate.py')
    write('filter_scope',PCBF/'filter_scope.py')
    write('peer_contract',PSF/'peer_contract.py',[('MAX_QUERIES=2500','MAX_QUERIES=11520',1),('k<57800','k<57600',1)])
    write('current_request',PSF/'current_request.py',[('k<57800','k<57600',1)])
    write('navigation',PSF/'navigation.py',[
        ('MAX_QUERIES=2500','MAX_QUERIES=11520',1),
        ("assert v.count<=57800 and normal<=12500,'FILTER_PHYSICAL_NATIVE_LIMIT'","assert v.count<=57600 and normal<=57600,'FILTER_PHYSICAL_NATIVE_LIMIT'",1),
        ("shadow,_,_=proof_for([raw.copy()for _ in range(10)]", "assert v.count+5+2200+200<=60000,'FORMAL_COMPLETE_STOP_AND_ERROR_RESERVE'\n   shadow,_,_=proof_for([raw.copy()for _ in range(10)]",1)])
    write('native_client',PSF/'native_client.py',[('2500','11520',3)])
    write('worker_psf',PSF/'native_worker.py',[('2500','11520',1)])
    write('worker_pcbf',PCBF/'native_worker.py',[
        ("auth['maximum_queries']==100","auth['maximum_queries']==11520",1),
        ('calls=0;total_returns=0;start=', 'calls=0;last_native=None;total_returns=0;start=',1),
        ("decode(raw,calls,METHOD,auth['run_id']);current=frame['current'];request=frame['request']", "decode(raw,calls,METHOD,auth['run_id'],last_native=last_native);current=frame['current'];request=frame['request'];last_native=current['native']",1)])
    write('audit_component',PSF/'audit_component.py',[('2500','11520',2), ("allowed=bool(numeric.get('passed')and numeric.get('original_hard_geometry_passed')and numeric.get('maximum_slack',float('inf'))<=1e-7)", "allowed=(load('V2252_method_eligibility',C/'eligibility.py').admissible(method,numeric))",1)])
    write('driver',R/'experiments/v2251_cold_recording_adoption/driver.py', [('experiments.v2251_cold_recording_adoption.driver_binding','experiments.v2252_original32_filter_assembly.driver_binding',1)])
    body=dict(schema='V2252_MATERIALIZED_ORIGINAL32_SHARED_FILTER_IMPLEMENTATION',rows=rows,
              shared_frontend='V2151 full route, gear handoff, 32ray causal evidence, PP0.6/speed0.08',
              method_cores=dict(PSF='V2151 original minimizer',PCBF='V2162 conditioned minimizer; previous runtime never admitted'),
              same_nominal_frontend_mapping_query_period_supervisor_source=True,
              maximum_queries=11520,maximum_actual=60000,complete_stop=2200,error_stop=200,
              formal48_executed=0,physical_authority=False,
              unresolved=['full external import/dynamic Source closure','source qualification and remote restore','full normal and exceptional worst-case capacity','internal exception bound','real original replay and independent audit','SCCR/PRIEST source assembly'])
    (C/'ASSEMBLY.json').write_text(json.dumps(body,indent=2)+'\n')
if __name__=='__main__':main()
