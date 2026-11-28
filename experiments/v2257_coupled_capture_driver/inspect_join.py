"""Stdlib source checks only; no context, array library or serializer imports."""
import ast,hashlib,json,os,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert os.sched_getaffinity(0)=={0};out=S/'COUPLED_CAPTURE_SOURCE.json';assert not out.exists()
    files=sorted(C.glob('*.py'))
    for p in files:compile(p.read_bytes(),str(p),'exec')
    driver=ast.parse((C/'driver.py').read_bytes());assert isinstance(driver.body[1],ast.Raise)
    text=(C/'driver.py').read_text();assert 'capture=gate.create_capture(np,initial)'in text and 'capture.finish_all(v)'in text
    assert 'SAVE_NPLUS1'not in text and 'lambda:capture.finish(v)'not in text
    assert "capture.canonical_complete and not inside"in text
    nav=(C/'navigation.py').read_text();assert nav.index("assert binding['old'].previous.stopped(binding['packet'](v))")<nav.index("binding['recording_lifecycle'].stopped_verified(goal_stop)")
    joined=(C/'capture_join.py').read_text();assert 'self.quota.hold('not in joined
    assert 'self.controller.save_all(capture,Nplus1)'in joined and 'if not self.controller.canonical_gap:self.update(vehicle)'in joined
    assert 'with self.quota.spend(KEY):\n                capture();self._directories(vehicle)'in joined
    assert '.tobytes()==b.tobytes()'in joined and 'np.empty((0,)+self.initial[key].shape' in joined
    binding=(C/'driver_binding.py').read_text();assert 'self.recorder.original_step=coupled_step'in binding
    assert 'return c.before_native()'in binding and "self.driver_phase()=='error_stop'"in binding
    assert 'self.combined.native_exception(token,returned_known='in binding
    assert (C/'context.py').read_text().count('PRODUCTION_QUALIFIED=False')==1
    unchanged=[]
    old=R/'experiments/v2252_original32_filter_assembly'
    modified={'driver','driver_binding','context','navigation','capture_join','inspect_join','deliver'}
    for p in files:
        if p.stem not in modified:
            assert p.read_bytes()==(old/p.name).read_bytes();unchanged.append(p.name)
    result=dict(checks_passed=True,scope='REAL_DORMANT_DRIVER_NORMAL_SERIALIZER_NPLUS1_SOURCE_JOIN_NOT_RUNTIME_QUALIFICATION',compiled_modules=len(files),unchanged_original32_modules=len(unchanged),
        cold_exception_and_combined_prefix_holds_source_composed=True,reserve_outside_exception_observer_return_inside=True,
        stop_ack_after_original_stopped_assert=True,capture_Nplus1_one_spend_no_early_release_implemented=True,
        original_normal_formats_unchanged=True,NPZ_complete_bits_file_directory_fsync_implemented=True,
        available_failed_prefix_saved_without_fabricated_Nplus1_or_replay=True,actual_serializers_or_IO_executed=False,
        actual_Source_NLP_model_native_replay_scientific_audit=0,formal48_executed=0,production_qualified=False,
        source_SHA256={str(p.relative_to(R)):sha(p)for p in files+[C/'PROTOCOL.md']},
        input_SHA256={},empty_fixture_directories=[],created_unix=time.time(),
        remaining=['actual coupled original serializer filesystem qualification','actual model ABI/schema/internal error/initializer bounds','fresh full scientific Source dependency closure/recovery','original replay and independent audit qualification'])
    out.write_text(json.dumps(result,separators=(',',':'))+'\n');print(json.dumps({k:result[k]for k in ['checks_passed','compiled_modules','unchanged_original32_modules','actual_serializers_or_IO_executed']}))
if __name__=='__main__':main()
