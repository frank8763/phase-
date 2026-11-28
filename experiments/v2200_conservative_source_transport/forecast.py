"""Hash and stream actual new Python bytes to a counting sink; execute none."""
import datetime
import gzip
import hashlib
import io
import json
import os
import signal
import tarfile
import time
from pathlib import Path

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program'
M = 1048576

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

class Sink:
    def __init__(self): self.bytes = 0; self.digest = hashlib.sha256()
    def write(self, data): self.bytes += len(data); self.digest.update(data); return len(data)
    def flush(self): pass

def main():
    assert os.sched_getaffinity(0) == {5}
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('FULL_SOURCE_FORECAST120S')))
    signal.alarm(120); start = time.monotonic(); visited = set()
    def inherited(path):
        path = path.resolve(); assert path.is_relative_to(R / 'runs') and path.name == 'SOURCE_FREEZE.json'
        assert path not in visited and len(visited) < 64 and path.stat().st_size <= 4*M
        visited.add(path); record = json.loads(path.read_bytes()); files = {}
        if 'inherit_freeze_path' in record:
            parent = R / record['inherit_freeze_path']; assert sha(parent) == record['inherit_freeze_sha256']
            files.update(inherited(parent))
        assert all(n not in files or files[n] == h for n, h in record['files'].items())
        files.update(record['files']); return files
    old_path = R / 'runs/v2185_raw_command_original_response/SOURCE_FREEZE.json'
    old = inherited(old_path); assert len(old) == 29707
    python_files = {}; new = {}; new_bytes = 0; mismatches = []
    for domain in ['experiments', 'current', 'runtime', 'tools']:
        for path in sorted((R / domain).rglob('*.py')):
            if path.is_symlink(): continue
            assert path.is_file() and path.resolve().is_relative_to(R)
            name = str(path.relative_to(R)); digest = sha(path); python_files[name] = digest
            if name in old:
                if old[name] != digest: mismatches.append(name)
            else:
                new[name] = digest; new_bytes += path.stat().st_size
    assert not mismatches, ('FROZEN_SOURCE_CHANGED', mismatches[:8])
    # Prospective manifest is explicitly in-memory and is not SOURCE_FREEZE.json.
    manifest = dict(scope='PROSPECTIVE_COMPLETE_CANONICAL_PYTHON_DOMAIN_NOT_SOURCE_QUALIFIED',
        inherit_freeze_path=str(old_path.relative_to(R)), inherit_freeze_sha256=sha(old_path),
        directory_domain=['experiments', 'current', 'runtime', 'tools'], files=new)
    manifest_raw = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    sink = Sink()
    with gzip.GzipFile(fileobj=sink, mode='wb', compresslevel=9, mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode='w|', format=tarfile.PAX_FORMAT) as archive:
            for name in sorted(new):
                path = R / name; raw = path.read_bytes(); assert hashlib.sha256(raw).hexdigest() == new[name]
                info = tarfile.TarInfo(name); info.size = len(raw); info.mode = 0o600; info.mtime = 0
                archive.addfile(info, io.BytesIO(raw))
            info = tarfile.TarInfo('PROSPECTIVE_PYTHON_SOURCE_DOMAIN.json'); info.size = len(manifest_raw); info.mode = 0o600; info.mtime = 0
            archive.addfile(info, io.BytesIO(manifest_raw))
    actual_archived_raw_bytes = new_bytes + len(manifest_raw)
    archive_round = ((sink.bytes + M - 1) // M) * M
    # This is a conservative stage forecast, not an activated accounting revision.
    source_io_forecast = 2 * archive_round + 32*M
    old_upper = 15231647744; shared = 8*M; preparation = 4*M; root_reserve = 512*M; typed_payload = 2*M
    source_peak = old_upper + shared + preparation + root_reserve + typed_payload + source_io_forecast
    runtime_peak = old_upper + shared + preparation + root_reserve + typed_payload + 272*M
    assert time.monotonic() - start < 120
    answer = dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        scope='ACTUAL_BYTE_IN_MEMORY_FULL_PYTHON_SOURCE_RECOVERY_FORECAST_NOT_QUALIFICATION',
        ordinary_python_source_files=len(python_files), inherited_members=29707,
        inherited_python_source_SHA_reverified=len(python_files) - len(new),
        additional_source_files=len(new), prospective_union_members=29707 + len(new),
        additional_source_bytes=new_bytes, prospective_manifest_raw_bytes=len(manifest_raw),
        all_additional_source_inventory_sha256=hashlib.sha256(json.dumps(new, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        all_python_inventory_sha256=hashlib.sha256(json.dumps(python_files, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        prospective_manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(),
        streamed_archive_members=len(new) + 1, streamed_archive_raw_member_bytes=actual_archived_raw_bytes,
        streamed_archive_bytes=sink.bytes, streamed_archive_sha256=sink.digest.hexdigest(),
        archive_file_or_manifest_file_written=False, Source_freeze_or_qualification_or_remote_claim=False,
        original4MiB_source_preparation_fit=source_io_forecast <= 4*M,
        prospective_manifest_alone_fits4MiB=len(manifest_raw) <= 4*M,
        original_serial_IO272MiB_fit=source_io_forecast <= 272*M,
        archive_and_readback_each_rounded_to_MiB=archive_round, source_io_with_download32MiB=source_io_forecast,
        source_stage_peak_forecast=source_peak, runtime_stage_peak_forecast=runtime_peak,
        conservative_peak_with_original_IO272MiB=max(source_peak, runtime_peak),
        global_cap=16106127360, fits_stage_forecast_original_global_cap=max(source_peak, runtime_peak) <= 16106127360,
        baseline_unchanged=14873092096, old_evidence_upper_unchanged=old_upper,
        shared8MiB_preparation4MiB_IO272MiB_root512MiB_task224MiB_caps_unchanged=True,
        prospective_stage_design_not_active_or_authorized=True, new_positive_compression_credit=0,
        numerical_module_binding_native_library_data_closure_and_recording_not_qualified=True,
        original_module_Predictor_Allocator_geometry_FFI_Source_plant_replay_audit_execution=0,
        original120_mechanism20_new8_unchanged=True, source_sha256=sha(Path(__file__)), wall_s=time.monotonic() - start)
    raw = json.dumps(answer, sort_keys=True, separators=(',', ':')).encode() + b'\n'; assert len(raw) <= 8192
    out = P / 'CONSERVATIVE_PYTHON_SOURCE_FORECAST.json'; assert not out.exists()
    with out.open('xb') as f: f.write(raw)
    print(json.dumps({k: answer[k] for k in ['additional_source_files', 'prospective_manifest_raw_bytes', 'streamed_archive_bytes', 'source_io_with_download32MiB', 'conservative_peak_with_original_IO272MiB', 'fits_stage_forecast_original_global_cap']}))

if __name__ == '__main__': main()
