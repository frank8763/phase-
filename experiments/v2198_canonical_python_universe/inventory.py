"""Fixed complete-directory Python coverage diagnosis; no legacy imports."""
import datetime
import hashlib
import json
import os
import time
from pathlib import Path

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    assert os.sched_getaffinity(0) == {5}
    begin = time.monotonic(); seen = set(); chain = []
    def inherited(path):
        path = path.resolve()
        assert path.is_relative_to(R / 'runs') and path.name == 'SOURCE_FREEZE.json'
        assert path not in seen and len(seen) < 64 and path.stat().st_size <= 4194304
        seen.add(path); value = json.loads(path.read_text()); result = {}
        chain.append(dict(path=str(path.relative_to(R)), sha256=sha(path)))
        if 'inherit_freeze_path' in value:
            parent = R / value['inherit_freeze_path']
            assert sha(parent) == value['inherit_freeze_sha256']
            result.update(inherited(parent))
        assert all(n not in result or result[n] == h for n, h in value['files'].items())
        result.update(value['files']); return result
    frozen = inherited(R / 'runs/v2185_raw_command_original_response/SOURCE_FREEZE.json')
    assert len(frozen) == 29707
    names = []; excluded_links = []; per_root = {}; missing = []
    for root in ['experiments', 'current', 'runtime', 'tools']:
        ordinary = []
        for path in sorted((R / root).rglob('*.py')):
            assert not any(part.lower() == 'stage' for part in path.relative_to(R).parts), 'STAGE_PATH_REFUSED'
            relative = str(path.relative_to(R))
            if path.is_symlink():
                excluded_links.append(relative); continue
            assert path.is_file() and path.resolve().is_relative_to(R)
            ordinary.append(relative); names.append(relative)
            if relative not in frozen:
                missing.append(dict(path=relative, bytes=path.stat().st_size, sha256=sha(path)))
        per_root[root] = dict(ordinary_Python_files=len(ordinary),
                              source_manifest_names_present=sum(n in frozen for n in ordinary))
    assert len(names) == len(set(names))
    # Fixed public failure witness; other missing files are disclosed without
    # loading any of them or trying to resolve their import aliases.
    assert any(x['path'] == 'experiments/v997_input_consistent_recovery/state_reference.py' for x in missing)
    missing_raw = json.dumps(missing, sort_keys=True, separators=(',', ':')).encode()
    saved = missing if len(missing_raw) <= 24576 else missing[:32]
    assert time.monotonic() - begin < 120
    result = dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        scope='FULL_DECLARED_CANONICAL_PYTHON_PATH_UNIVERSE_COVERAGE_ONLY_NOT_RUNTIME_QUALIFICATION',
        universe_roots=['experiments', 'current', 'runtime', 'tools'], per_root=per_root,
        ordinary_Python_files=len(names), frozen_source_members=len(frozen),
        universe_paths_sha256=hashlib.sha256('\n'.join(sorted(names)).encode()).hexdigest(),
        unlisted_Python_source_count=len(missing), unlisted_Python_source_bytes=sum(x['bytes'] for x in missing),
        complete_missing_rows_sha256=hashlib.sha256(missing_raw).hexdigest(),
        missing_rows_complete=len(saved) == len(missing), missing_rows=saved,
        symlink_paths_not_followed=excluded_links, source_manifest_chain=chain,
        all_inherited_source_bytes_reverified=False, class_or_runtime_dependency_closure_proven=False,
        original_source_modules_functions_controllers_models_Source_qualification_physics_replay_audit=0,
        old_scope_rerun_or_one_missing_pin_repair=False, source_scopes_and_deadlines_unchanged=True,
        original120_mechanism20_new8_unchanged=True,
        implication='Any future whole-module source design must cover its complete declared universe or prove a complete smaller closure before qualification. This census alone grants no execution authority.',
        source_sha256=sha(Path(__file__)), wall_s=time.monotonic() - begin)
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    assert len(raw) <= 49152
    out = P / 'CANONICAL_PYTHON_UNIVERSE.json'; assert not out.exists()
    with out.open('xb') as f: f.write(raw)
    print(json.dumps(dict(universe=len(names), missing=len(missing), missing_bytes=sum(x['bytes'] for x in missing), missing_rows_complete=len(saved) == len(missing), output_bytes=len(raw), original_execution=0)))

if __name__ == '__main__':
    main()
