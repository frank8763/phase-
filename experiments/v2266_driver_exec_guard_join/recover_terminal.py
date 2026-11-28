"""Read-only terminal repair after archive upload; no push/create/upload rerun.

This late pure-IO helper is LOCAL after V2266 archive. It requires a future
independent Release member SHA; never claim it was in the earlier Git/archive.
"""
import fcntl,hashlib,importlib.util,json,os,subprocess,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;H=R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md'
sp=importlib.util.spec_from_file_location('V2266_failed_terminal_IO_original',C/'deliver.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
def main():
 assert os.sched_getaffinity(0)=={5};m.budget();assert m.bootstrap()['c']=='SCPRAI'
 expected=json.loads(sys.argv[1]);head=m.d.call(['git','rev-parse','HEAD']).decode().strip();assert head=='40d9837d9277bca2bb3cef74bd14757dc5ed4e9e'
 release=json.loads(m.d.gh(['api','repos/'+m.d.REPO+'/releases/tags/'+m.TAG]));assert release['target_commitish']==head
 assets={a['name']:a for a in release['assets']};names=['DERIVED_RUNTIME_CODE.tar.gz','DERIVED_RUNTIME_CODE.INDEX.json'];data={};actual=[]
 for name in names:
  a=assets[name];raw=m.d.gh(['api','repos/'+m.d.REPO+'/releases/assets/'+str(a['id']),'-H','Accept: application/octet-stream']);assert len(raw)==a['size'];data[name]=raw;actual.append(dict(name=name,id=a['id'],bytes=len(raw),sha256=m.d.sha(raw)))
 index=json.loads(data[names[1]]);archive=data[names[0]];assert index['commit']==head and index['archive']['sha256']==m.d.sha(archive)and index['archive']['bytes']==len(archive)
 for block in index['blocks']:
  raw=archive[block['offset']:block['offset']+block['bytes']];assert len(raw)==block['bytes']and m.d.sha(raw)==block['sha256']
 m.d.check(archive,index['files'])
 report_name='runs/v2152_weekend_research_program/V2266_DRIVER_EXEC_GUARD_JOIN.json';expected_raw=json.dumps(expected,separators=(',',':')).encode()+b'\n';assert next(r for r in index['files']if r['path']==report_name)['sha256']==m.d.sha(expected_raw)
 # The failed helper used report[input_SHA256] instead of the real nested
 # recipe_manifest[input_SHA256], AFTER all uploads/readback had completed.
 for name,h in expected['recipe_manifest']['input_SHA256'].items():assert m.d.sha((R/name).read_bytes())==h
 assert m.d.sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
 m.budget();helper_sha=m.d.sha(Path(__file__).read_bytes())
 final=dict(state='CLOSED_SOURCE_JOIN_REMOTE_RECOVERED_LATE_HELPER_LOCAL',precharge=dict(created_unix=m.pre['t'],joint_before=m.pre['j'],maximum_added_allocated=0,prep_source_upper=524288,maximum_scope_seconds=900),claims=m.bootstrap()['c'],commit=head,release_id=release['id'],release_url=release['html_url'],remote_git_blob_members=12,release_members=len(index['files']),actual_remote_block_member_whole_index_SHA=True,archive_bytes=len(archive),archive_sha256=m.d.sha(archive),index_sha256=m.d.sha(data[names[1]]),assets=actual,report_member=report_name,report_sha256=m.d.sha(expected_raw),first_terminal_error="KeyError('input_SHA256')",first_error_after_both_uploads=True,readonly_recovery=True,no_second_push_ref_create_archive_upload=True,late_repair_helper=str(Path(__file__).relative_to(R)),late_repair_helper_sha256=helper_sha,late_helper_in_old_Git_or_Release=False,late_helper_requires_future_independent_Release=True,compiled_modules=expected['compiled_modules'],unchanged_original32_modules=expected['unchanged_original32_modules'],driver_entry_context_history_AST_erasures_exact=True,context_Deny_calls=expected['actual_context_Deny_calls'],guard_lifetime_source_join_implemented=True,namespace_audit_compilation_only=expected['namespace_relocation'],guard_installed=False,full_runtime_closure_qualified=False,original_model_factory_runner_predictor_history_auditor_calls=0,source_numeric_native_IO_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,REVIEW_exact=True,both_locks_held=True,all_inputs_anchors_retained=True,cleanup_bytes=0,new_global_credit=0,late_checkpoint_LOCAL=True,created_unix=time.time(),next='Cover late pureIO repair helper in a future independent Release without resealing old source; then complete actual scientific gate evidence; no plant admission from source join')
 text='# AUTHORITATIVE V2266 source-join archive remotely verified; terminal repair, late helper LOCAL\n\n'+json.dumps(final,separators=(',',':'))+'\n\nFirst terminal helper KeyError AFTER both assets passed remote SHA is retained. Read-only original-window recovery rechecked actual archive/block/member/whole/index and nested actual input SHA, no mutation repeat. Late repair helper is NOT in old Git/Release and must be covered by a future independent Release. Driver/source join52compiled43unchanged and namespace compiler source evidence only; guard/owner not installed/admitted.0Source/model/numeric/native/IO/replay/audit/formal48; original120/20/new8 unchanged. Current/latest terminal LOCAL/no recursion; delegation continues MondayNov30stopneworiginal07/finish09.\n'
 assert len(text.encode())<=4096
 with H.open('w')as f:f.write(text);f.flush();os.fsync(f.fileno())
 print(json.dumps(dict(recovered=True,release_id=release['id'],members=len(index['files']),joint=m.joint(),late_helper_sha256=helper_sha)))
if __name__=='__main__':
 fs=[]
 try:
  for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
   f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fs.append(f)
  main()
 finally:
  for f in fs:f.close()
