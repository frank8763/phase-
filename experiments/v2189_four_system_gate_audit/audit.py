"""Static four-integration gate contrast; no legacy or model module execution."""
import ast,datetime,hashlib,json,os
from pathlib import Path
R=Path(__file__).resolve().parents[2];P=R/'runs/v2152_weekend_research_program'
SPEC={
 'DWA':('experiments/v1922_dwa_five_admission_checked',[(54,59),(66,79)],10,[10,5]),
 'RPP':('experiments/v1978_rpp_first_common_round',[(69,75)],5,[5]),
 'MPPI':('experiments/v2042_mppi_core_preload_exact_proof',[(68,74)],5,[5]),
 'SVG-MPPI':('experiments/v2116_svg_remaining_five_source_boundary',[(69,83)],5,[10,5]),
}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def main():
 assert os.sched_getaffinity(0)=={5};out=P/'FOUR_SYSTEM_GATE_SOURCE_AUDIT.json';assert not out.exists()
 pre=json.loads((P/'FOUR_SYSTEM_GATE_AUDIT_PRECHARGE.json').read_text());assert pre['new_metadata_upper']==16384
 rows=[]
 for method,(directory,spans,cadence,prefixes)in SPEC.items():
  base=R/directory;response=base/'response.py';nav=base/'navigation.py';raw=response.read_bytes();tree=ast.parse(raw);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='prove')
  text=nav.read_text();lines=text.splitlines();witnesses=[dict(start=a,end=b,selected_lines=[dict(line=i,text=lines[i-1])for i in range(a,b+1)if any(s in lines[i-1]for s in ['query(','range(5)','range(10)','range(2200)','COMMAND_DOMAIN','admissible('])])for a,b in spans]
  assert 'range(2200)'in text and all('range('+str(n)+')'in text for n in prefixes)
  rows.append(dict(method=method,navigation_path=str(nav.relative_to(R)),navigation_sha256=sha(nav.read_bytes()),response_path=str(response.relative_to(R)),response_sha256=sha(raw),prove_function_AST_sha256=sha(ast.dump(node,include_attributes=False).encode()),selected_line_witnesses=witnesses,controller_query_native_period_from_selected_loop=cadence,proposed_command_predictive_prefixes_before_move=prefixes,each_zero_tail_native=2200,all_12_assignments_source_lineage_verified_here=False))
 assert len({r['prove_function_AST_sha256']for r in rows})==1
 v=dict(created_at=datetime.datetime.now().astimezone().isoformat(),scope='STATIC_FOUR_SELECTED_INTEGRATION_VERSIONS_NOT_COMPLETE_TRIAL_REAUDIT',same_prove_function_AST=True,rows=rows,candidate_prefix_and_query_period_equal=False,novel_cause_or_published_algorithm_failure_established=False,old_outcomes_reclassified=False,new_common_group_physical_or_source_qualified=False,repository_model_FFI_queries_physics_replay_audit_Source=0,preparation_failure_preserved='FOUR_SYSTEM_AUDIT_FIRST_FAILURE.json; full-excerpt version retained, output cap unchanged.',conclusion='A common predicate function is insufficient to establish a matched execution supervisor: candidate prefix and controller query period also require explicit agreement. Observed differences do not identify the cause of individual refusals.',source_SHA256={str(Path(__file__).relative_to(R)):sha(Path(__file__).read_bytes())})
 raw=json.dumps(v,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n';assert len(raw)<=8192
 with out.open('xb')as f:f.write(raw)
 print(json.dumps(dict(same_prove_AST=True,systems=4,output_bytes=len(raw),profiles={r['method']:[r['controller_query_native_period_from_selected_loop'],r['proposed_command_predictive_prefixes_before_move']]for r in rows})))
if __name__=='__main__':main()
