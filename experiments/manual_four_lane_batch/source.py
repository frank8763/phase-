"""Complete module derivations selecting batch records and PHLOG02.

This is a fresh source selection. It does not grant qualification or change
the original 60000-native production ceiling, safety predicates or task cap.
"""

import ast
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from experiments.manual_four_lane import packed_driver_source, production_source
from experiments.manual_four_lane_batch import audit_sources, console_source


R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = production_source.BASE
SCCR = production_source.SCCR
LAYOUT = 'PHREC1_BATCH'


def cold_case_check(quota):
    # Preserve the full production holds even during fixed-stop qualification.
    from experiments.manual_four_lane_batch.production_capacity import GLOBAL_BYTES, bound
    if quota.limits['storage_limit_bytes']==GLOBAL_BYTES:
        proof=bound()
        import context
        if context.METHOD in ('SCCR','PRIEST'):
            from experiments.manual_four_lane_batch.production_capacity import remaining_bound, selected
            if not selected(context):
                raise ValueError('REMAINING_METHOD_STORAGE_SOURCE_NOT_SELECTED')
            proof=remaining_bound(context.METHOD)
        if quota.grant is not None or quota.holds or quota.spending:
            raise ValueError('COMPLETE_CASE_PREHOLD_BEFORE_INITIALIZER')
        return quota.admit(proof['total_bytes']-65536,'COMPLETE_CASE_ALL_WRITERS_BEFORE_INITIALIZER')
    return packed_driver_source.cold_case_check(quota)


def audit(*args, **kwargs):
    import context
    access = context.BATCH_ACCESS
    if access is None or access.writer is not None:
        raise ValueError('BATCH_SCIENTIFIC_AUDIT_REQUIRES_INDEPENDENT_SEAL')
    # The old audit imports this one exact alias. Its raw body and producer
    # are registered in this Source; no generic module exemption is used.
    context.load('phase_bound_batch_audit_console',
                 R/'experiments/manual_four_lane/audit_console.py')
    return packed_driver_source.audit(*args, **kwargs)


def batch_audit(raw, path):
    body, changes = audit_sources.audit_body(raw, path, record_name='batch_records')
    return body


@lru_cache(maxsize=6)
def bodies(method, native_prediction=False):
    chosen = dict(packed_driver_source.bodies(method))
    edit = production_source.replace_once
    if method == 'SCCR':
        audit_path = SCCR/'union_audit.py'
        # The fixed-stop auditor passes an explicit frame ordinal at t0.
        # SCCR also checks contiguous native cadence during recurrent control.
        body = edit(chosen[audit_path], b'route,previous_wp,previous):',
                    b'route,previous_wp,previous,*,frame_index=None):')
        body = edit(body, b"counts=record['model_counts'];index=k//5",
            b"counts=record['model_counts'];index=k//5\n"
            b" if frame_index is not None and (type(frame_index) is not int or "
            b"frame_index!=index):raise ValueError('SCCR_FRAME_ORDINAL_OR_NATIVE_CADENCE')")
        # The recurrent audit enumerates frames and proposals. In a batch
        # recording those records exist only in the sealed logical store.
        chosen[audit_path] = batch_audit(body, audit_path)
    path = BASE/'driver.py'
    raw = chosen[path]
    raw = edit(raw,
        b' from experiments.manual_four_lane.packed_driver_source import cold_case_check, audit',
        b' from experiments.manual_four_lane_batch.source import cold_case_check, audit')
    raw = edit(raw, b" def save(name,value):return quota.atomic(out/name,value,atomic)",
        b" record_session=None\n def save(name,value):\n"
        b"  if record_session is not None:return record_session.save(name,value,atomic)\n"
        b"  return quota.atomic(out/name,value,atomic)")
    raw = edit(raw, b";q=binding['q'];np=q.np\n",
        b";q=binding['q'];np=q.np\n"
        b"    from experiments.manual_four_lane_batch.runtime import Session\n"
        b"    record_context=__import__('context')\n"
        b"    _,record_core=record_context.frozen_core()\n"
        b"    record_session=Session(record_context,np,quota,append_progress=record_core.get('append_progress_records') is True,compact_paths=record_core.get('complete_record_capacity') is True)\n")
    raw = edit(raw,
        b"     if result.get('applied_journal_receipt')and result.get('evidence_saved')",
        b"     if record_session is not None:\n"
        b"      result['batch_records']=attempt('BATCH_RECORD_SEAL',record_session.seal)\n"
        b"     if result.get('batch_records')and result.get('applied_journal_receipt')and result.get('evidence_saved')")
    raw = edit(raw, b'   quota.write_enforcement_active=False;',
        b'   if record_session is not None:record_session.close()\n'
        b'   quota.write_enforcement_active=False;')
    if native_prediction:
        raw = edit(raw,
            b"    _,record_core=record_context.frozen_core()\n",
            b"    _,record_core=record_context.frozen_core()\n"
            b"    if record_core.get('native_prediction_evidence') is not True:\n"
            b"     raise ValueError('FROZEN_NATIVE_PREDICTION_SELECTION_REQUIRED')\n")
        raw = edit(raw,
            b"     if record_session is not None:\n",
            b"     if 'predictive_arrays' in binding:\n"
            b"      def close_predictions():\n"
            b"       binding['predictive_arrays'].close()\n"
            b"       return True\n"
            b"      result['prediction_evidence_closed']=attempt('CLOSE_PREDICTION_WRITER',close_predictions)\n"
            b"     if record_session is not None:\n")
        raw = edit(raw,
            b"and result.get('applied_journal_receipt')and result.get('evidence_saved')",
            b"and result.get('prediction_evidence_closed')and result.get('applied_journal_receipt')and result.get('evidence_saved')")
        from experiments.manual_four_lane_batch.paired_prediction import response_body
        from experiments.manual_four_lane_batch.proof_service_source import native_body
        response = BASE/'response.py'
        original = response.read_bytes()
        chosen[response] = response_body(original, expected_sha=sha256(original).hexdigest())
        service = BASE/'evidence_service.py'
        chosen[service] = native_body(service.read_bytes())
        runtime=BASE/'runtime_binding.py'
        runtime_body=runtime.read_bytes()
        runtime_body=edit(runtime_body,
            b"budget.O=output;budget.RAW=output;budget.LIMIT=224*1024**2",
            b"scope_limit=read(O/'LIMITS_DRAFT.json')['maximum_task_evidence_bytes']\n"
            b" budget.O=output;budget.RAW=output;budget.LIMIT=scope_limit")
        runtime_body=edit(runtime_body,b"budget.used()+extra<=224*1024**2",
                          b"budget.used()+extra<=scope_limit")
        chosen[runtime]=runtime_body
        navigation = R/'experiments/manual_four_lane/navigation.py'
        chosen[navigation] = edit(navigation.read_bytes(),
            b" l=load('common_original_full_response',C/'response.py')",
            b" prove=binding['predictive_arrays'].prove")
        chosen[navigation] = edit(chosen[navigation],
            b'(K,ss,uu,mm)=l.prove(q,M,p,requests,Q,cs)',
            b'(K,ss,uu,mm)=prove(q,M,p,requests,Q,cs)')
    chosen[path] = raw
    # Keep physical RecordAccess parameters distinct from logical batch access.
    for path in tuple(chosen):
        if path.name == 'audit_component.py':
            chosen[path] = batch_audit(chosen[path], path)
    depth = audit_sources.depth_body(method)
    tree = ast.parse(depth)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == 'records':
            node.id = 'batch_records'
    chosen[SCCR/'depth.py'] = (ast.unparse(ast.fix_missing_locations(tree))+'\n').encode()
    path = R/'experiments/manual_four_lane/audit_console.py'
    console = console_source.audit_body()
    if method == 'PRIEST':
        console = edit(console, b'frame=read(path);shared=verify_shared_frame(frame,source)',
                       b"frame=read(path)['frame'];shared=verify_shared_frame(frame,source)")
        console = edit(console, b" assert len(inputs)==len(sensors),'UNCOMMITTED_FILTER_SENSOR_RECORD'",
                       b" refusals=sorted(out.glob('FILTER_QUERY_*_ORIGIN_REFUSAL.json'))\n"
                       b" if refusals:\n"
                       b"  from experiments.manual_dec01_remaining.priest_departure import ORIGIN_REFUSAL_AUTHORIZATIONS\n"
                       b"  assert ORIGIN_REFUSAL_AUTHORIZATIONS.intersection(source) and len(refusals)==1 and refusals[0].name==f'FILTER_QUERY_{len(inputs):04d}_ORIGIN_REFUSAL.json','TERMINAL_FILTER_SENSOR_ONLY_AFTER_PROVEN_REFUSAL'\n"
                       b"  inputs.extend(refusals)\n"
                       b" assert len(inputs)==len(sensors),'UNCOMMITTED_FILTER_SENSOR_RECORD'")
    chosen[path] = batch_audit(console, path)
    chosen[R/'experiments/manual_four_lane/filter_client.py'] = console_source.factory_body()
    path = R/'experiments/manual_four_lane/assembly.py'
    raw = path.read_bytes()
    raw = edit(raw, b' source_bodies=bodies(method)',
        b' source_bodies={name:context.derived(SCCR/name) or body for name,body in bodies(method).items()}')
    raw = edit(raw, b'    module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module',
        b'    module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module\n'
        b'    module.batch_records=context.BATCH_ACCESS')
    chosen[path] = raw
    for path, raw in chosen.items():
        compile(raw, str(path), 'exec', dont_inherit=True)
    return chosen
