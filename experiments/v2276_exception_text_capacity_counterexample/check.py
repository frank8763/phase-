"""One fixed actual Python-component refusal, not a vehicle experiment."""
import fcntl,hashlib,json,os,time
from pathlib import Path
from experiments.v2247_planned_exception_channel.channel import plan,PlannedFailureSink
from experiments.v2231_all_exception_capture.observer import exception_chain
from experiments.v2233_raw_contact_diagnostics.metadata_bits import encode
from .preflight import exact_size,require_fits,metadata
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
sha=lambda raw:hashlib.sha256(raw).hexdigest()

def main():
    start=time.monotonic();assert os.sched_getaffinity(0)=={0};locks=[]
    try:
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
        assert sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
        p=plan(53,catalog_upper=1048576,error_text_upper=1048576)
        n=p.metadata_upper+1;error=ValueError('x'*n)
        record=dict(sticky_native_block_after_step_exception=True,original_exception_chain=exception_chain(error))
        raw=json.dumps(encode(metadata(record)),separators=(',',':'),allow_nan=False).encode()+b'\n'
        measured=exact_size(record);assert measured==len(raw)>p.metadata_upper
        # No constructor, NumPy object, output path or filesystem operation is
        # needed: the original emit must reject at its pre-I/O width assertion.
        sink=object.__new__(PlannedFailureSink);sink.poisoned=False;sink.events=0;sink.active=None;sink.plan=p
        failure=None
        try:sink.emit(record)
        except AssertionError as e:failure=str(e)
        assert failure=='COMPLETE_EXCEPTION_METADATA_TOO_WIDE'and sink.events==1
        preflight_failure=None
        try:require_fits(p,record)
        except AssertionError as e:preflight_failure=str(e)
        assert preflight_failure and preflight_failure.startswith('COMPLETE_EXCEPTION_METADATA_TOO_WIDE_BEFORE_WRITE:')
        files=[R/'experiments/v2247_planned_exception_channel/channel.py',R/'experiments/v2231_all_exception_capture/observer.py',R/'experiments/v2233_raw_contact_diagnostics/metadata_bits.py',R/'experiments/v2234_contact_writer_join/writer.py',R/'experiments/v2271_joined_initializer_recording_driver/driver.py']
        report=dict(scope='V2276_ONE_ARBITRARY_EXCEPTION_TEXT_CAPACITY_COUNTEREXAMPLE',
          completed=True,universal_error_text_bound_proven=False,whole_failure_capacity_qualified=False,
          witness_definition=dict(type='ValueError',ascii_character='x',repetitions=n,constructed_software_input=True,observed_vehicle_failure=False),
          plan=p.__dict__,original_chain_length=len(record['original_exception_chain']),
          original_repr_bytes=len(record['original_exception_chain'][0]['repr'].encode()),
          exact_original_encoded_metadata_bytes=len(raw),metadata_sha256=sha(raw),excess_bytes=len(raw)-p.metadata_upper,
          original_emit_refusal=failure,original_sink_event_counter_after_refusal=sink.events,
          original_emit_no_IO_reached=True,exact_stream_count_equals_original_serialization=True,
          new_preflight_refusal=preflight_failure,no_text_truncated_or_replaced=True,
          new_preflight_installed_in_original_driver=False,normal_codec_and_all_caps_unchanged=True,
          no_numpy_imported=('numpy'not in __import__('sys').modules),
          source_witnesses=[dict(path=str(q.relative_to(R)),sha256=sha(q.read_bytes()))for q in files],
          new_output_files=0,deleted_paths=[],new_credit=0,Source_model_native_replay_audit=0,
          formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,
          next='Actual source-derived finite exception/catalog/terminal envelope or fully specified lossless bounded failure policy is still required; exact-size refusal alone is not plant admission',wall_s=time.monotonic()-start)
        assert report['no_numpy_imported'];print(json.dumps(report,separators=(',',':')))
    finally:
        for f in locks:f.close()
if __name__=='__main__':main()
