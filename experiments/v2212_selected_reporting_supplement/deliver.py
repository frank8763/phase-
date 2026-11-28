"""One selected reporting archive; no scientific runtime imports or authority."""
import datetime
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program'
C = Path(__file__).resolve().parent
GH = R / 'tools/phase_storage_20261107/vendor/gh'
REPO = 'frank8763/phase-'
TAG = 'phase-v2212-selected-reporting-20261128'
HEAD = 'd6dae405ab559a79540609d16ff169ae2f24b961'
REVIEW = '4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
ARCHIVE = P / 'V2212_SELECTED_REPORTING.tar.gz'
INDEX = P / 'V2212_SELECTED_REPORTING.INDEX.json'
JOURNAL = P / 'V2212_REPORTING_OPERATIONS.jsonl'
CLOSURE = P / 'V2212_REPORTING_REMOTE_CLOSURE.json'
START = time.monotonic()
HARD_END = datetime.datetime(2026, 11, 29, 9,
    tzinfo=datetime.timezone(datetime.timedelta(hours=8))).timestamp()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def allocated():
    return sum(p.lstat().st_blocks * 512 for root in [P, R / 'runs/v2181_combined_close_reservation']
               for p in [root, *root.rglob('*')])


def budget(extra=0):
    pre = json.loads((P / 'REPORT_SUPPLEMENT_PRECHARGE.json').read_bytes())
    assert allocated() + extra <= pre['joint_before'] + pre['metadata_and_transport_upper'] <= 2097152
    assert time.monotonic() - START < 600 and time.time() < HARD_END


def journal(event):
    raw = json.dumps(dict(unix=time.time(), **event), separators=(',', ':')).encode() + b'\n'
    assert (JOURNAL.stat().st_size if JOURNAL.exists() else 0) + len(raw) <= 4096
    budget(4096 if not JOURNAL.exists() else 0)
    with JOURNAL.open('ab') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def put(path, value, cap):
    raw = json.dumps(value, separators=(',', ':'), allow_nan=False).encode() + b'\n'
    assert len(raw) <= cap
    budget(((len(raw) + 4095) // 4096) * 4096)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return raw


def command(args, *, mutation=None, timeout=60):
    budget()
    assert sha(GH.read_bytes()) == TOOL_SHA
    if mutation:
        journal(dict(event='claim', op=mutation))
    try:
        result = subprocess.run([str(GH), *args], cwd=R, capture_output=True,
            timeout=timeout, env=dict(os.environ, GODEBUG='http2client=0'))
    except BaseException as error:
        if mutation:
            journal(dict(event='unknown', op=mutation, error=repr(error)))
        raise
    assert len(result.stdout) <= 1048576 and len(result.stderr) <= 16384
    if mutation:
        journal(dict(event='return', op=mutation, rc=result.returncode,
                     stdout_sha256=sha(result.stdout), stderr_sha256=sha(result.stderr)))
    return result


def gh(args, **kwargs):
    result = command(args, **kwargs)
    assert result.returncode == 0, 'GH_FAILED:' + result.stderr.decode(errors='replace')[-300:]
    return result.stdout


def verify_archive(raw, rows):
    expected = {r['path']: r for r in rows}
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        for member in archive:
            assert member.isfile() and member.name in expected and member.name not in seen
            seen.add(member.name)
            record = expected[member.name]
            assert member.size == record['bytes']
            payload = archive.extractfile(member).read()
            assert len(payload) == record['bytes'] and sha(payload) == record['sha256']
    assert seen == set(expected)


def execute():
    assert os.sched_getaffinity(0) == {5}
    assert not any(p.exists() for p in [JOURNAL, ARCHIVE, INDEX, CLOSURE]), 'SCOPE_ALREADY_USED_NO_RETRY'
    assert sha((R / 'REVIEW_PENDING').read_bytes()) == REVIEW
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=R, text=True).strip() == HEAD
    budget()
    current = json.loads((P / 'CLAIM_PROVENANCE_INDEX.json').read_bytes())
    names = {r['path'] for r in current['entries']}
    for prefix in ['v2205_orientation_objective_diagnosis', 'v2206_sccr_projection_sensitivity',
                   'v2207_onward_contrast_semantics', 'v2208_fixed_development_analysis_plan',
                   'v2209_filter_nominal_source_witness', 'v2210_claim_provenance_index',
                   'v2211_manuscript_coherence', C.name]:
        names.update(str(p.relative_to(R)) for p in (R / 'experiments' / prefix).iterdir()
                     if p.is_file() and p.suffix in ['.py', '.md', '.json'])
    names.update(str((P / n).relative_to(R)) for n in ['CLAIM_PROVENANCE_INDEX.json',
        'CLAIM_PROVENANCE_INDEX_V2210_SNAPSHOT.json', 'CHECKPOINT_V2211_MANUSCRIPT_COHERENCE.json'])
    for name in list(names):
        if name.endswith('.json'):
            value = json.loads((R / name).read_bytes())
            for field in ['input_SHA256', 'input_sha256']:
                if isinstance(value.get(field), dict):
                    for n, digest in value[field].items():
                        if (R / n).is_file() and len(str(digest)) == 64:
                            names.add(n)
    rows = []
    store = {}
    for name in sorted(names):
        p = R / name
        assert p.resolve().is_relative_to(R) and not p.is_symlink()
        raw = p.read_bytes()
        assert len(raw) <= 2097152
        rows.append(dict(path=name, bytes=len(raw), sha256=sha(raw)))
        store[name] = raw
    assert sum(len(x) for x in store.values()) <= 4 * 1048576
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb', mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w|') as archive:
            for row in rows:
                member = tarfile.TarInfo(row['path'])
                member.size = row['bytes']
                member.mode = 0o644
                member.mtime = 0
                archive.addfile(member, io.BytesIO(store[row['path']]))
    raw = buffer.getvalue()
    assert len(raw) <= 320 * 1024
    verify_archive(raw, rows)
    index = dict(schema=1, scope='SELECTED_LATE_REPORTING_ONLY_NO_RUNTIME_SOURCE_QUALIFICATION',
        tag=TAG, target_commit_locator_only=HEAD, files=rows,
        archive=dict(name=ARCHIVE.name, bytes=len(raw), sha256=sha(raw)),
        blocks=[dict(offset=0, bytes=len(raw), sha256=sha(raw))],
        installed_IO_tool_sha256=TOOL_SHA, installed_IO_tool_not_archived=True,
        scientific_navigation_passed=False, mechanism_gain_established=False,
        complete_dependency_or_runtime_restoration_claim=False,
        new_code_not_claimed_in_target_Git_commit=True)
    index_raw = put(INDEX, index, 48 * 1024)
    budget(((len(raw) + 4095) // 4096) * 4096 + 12288)
    with ARCHIVE.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    st = ARCHIVE.stat()
    transport_stat = dict(bytes=st.st_size, mtime_ns=st.st_mtime_ns, device=st.st_dev,
                          inode=st.st_ino, sha256=sha(raw))
    journal(dict(event='frozen_local_archive', members=len(rows), archive_bytes=len(raw),
                 index_sha256=sha(index_raw), archive_sha256=sha(raw)))
    lookup = command(['api', 'repos/' + REPO + '/releases/tags/' + TAG], timeout=30)
    assert lookup.returncode != 0 and b'404' in lookup.stderr, 'NEW_TAG_NOT_CONFIRMED_ABSENT'
    release = json.loads(gh(['api', '--method', 'POST', 'repos/' + REPO + '/releases',
        '-f', 'tag_name=' + TAG, '-f', 'target_commitish=' + HEAD,
        '-f', 'name=Phase selected reporting supplement, 28 November 2026',
        '-f', 'body=Selected saved research evidence, current internal draft and late diagnostic code. Target commit is a locator only; later code exists in the assets, not that Git commit. No new navigation, mechanism benefit, runtime/source qualification or full dependency restoration is claimed.',
        '-F', 'draft=false', '-F', 'prerelease=false', '-f', 'make_latest=false'],
        timeout=30, mutation='create_new_reporting_release'))
    for target in [ARCHIVE, INDEX]:
        gh(['release', 'upload', TAG, str(target), '--repo', REPO],
           mutation='upload_' + target.suffix.replace('.', '') + ('_index' if target == INDEX else '_archive'))
    assets = json.loads(gh(['api', 'repos/' + REPO + '/releases/' + str(release['id']) + '/assets?per_page=100']))
    by_name = {a['name']: a for a in assets}
    archive_asset, index_asset = by_name[ARCHIVE.name], by_name[INDEX.name]
    assert archive_asset['size'] == len(raw) and index_asset['size'] == len(index_raw)
    remote_archive = gh(['api', '-H', 'Accept: application/octet-stream',
        'repos/' + REPO + '/releases/assets/' + str(archive_asset['id'])])
    assert len(remote_archive) == len(raw) and sha(remote_archive) == sha(raw)
    for block in index['blocks']:
        assert sha(remote_archive[block['offset']:block['offset']+block['bytes']]) == block['sha256']
    verify_archive(remote_archive, rows)
    remote_index = gh(['api', '-H', 'Accept: application/octet-stream',
        'repos/' + REPO + '/releases/assets/' + str(index_asset['id'])])
    assert len(remote_index) == len(index_raw) and sha(remote_index) == sha(index_raw)
    assert all(sha((R / row['path']).read_bytes()) == row['sha256'] for row in rows)
    st = ARCHIVE.stat()
    assert dict(bytes=st.st_size, mtime_ns=st.st_mtime_ns, device=st.st_dev,
                inode=st.st_ino, sha256=sha(ARCHIVE.read_bytes())) == transport_stat
    ARCHIVE.unlink()
    assert sha((R / 'REVIEW_PENDING').read_bytes()) == REVIEW
    proof = dict(passed=True, scope=index['scope'], release_url=release['html_url'],
        release_id=release['id'], tag=TAG, archive_asset_id=archive_asset['id'],
        index_asset_id=index_asset['id'], members=len(rows), archive_bytes=len(raw),
        archive_sha256=sha(raw), index_path=str(INDEX.relative_to(R)), index_sha256=sha(index_raw),
        actual_remote_every_block_member_whole_index_SHA=True,
        exact_transport_stat_before_cleanup=transport_stat,
        only_own_verified_archive_transport_deleted=True, all_inputs_sources_anchors_retained=True,
        installed_IO_tool_sha256=TOOL_SHA, new_code_is_Release_member_not_target_Git_commit=True,
        reporting_helper_in_archive=True, original120_mechanism20_new8_unchanged=True,
        source_qualification_or_push_or_model_plant_replay_audit=0,
        scientific_navigation_passed=False, mechanism_gain_established=False,
        complete_runtime_dependency_or_restoration_proof=False,
        created_unix=time.time(), boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        REVIEW_exact=True, both_locks_held_during_transport_cleanup=True)
    put(CLOSURE, proof, 4096)
    print(json.dumps(dict(passed=True, members=len(rows), archive_bytes=len(raw),
                         release_url=release['html_url'], transport_deleted=True)))


if __name__ == '__main__':
    TOOL_SHA = sha(GH.read_bytes())
    handles = []
    try:
        for name in ['runs/v648_static_unknown/execution.lock', 'runs/v1643_formal_parent_metadata/OWNER.lock']:
            handle = (R / name).open()
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            handles.append(handle)
        execute()
    except BaseException as error:
        if not CLOSURE.exists():
            put(CLOSURE, dict(passed=False, first_error=repr(error), retry_allowed=False,
                operations_may_have_unknown_outcome=True, no_new_scientific_result=True), 4096)
        print(json.dumps(dict(passed=False, first_error=repr(error))))
        raise SystemExit(1)
    finally:
        for handle in handles:
            handle.close()
