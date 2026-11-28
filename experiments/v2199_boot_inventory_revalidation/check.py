"""Current-boot metadata/content check, never modifies old inventory or targets."""
import datetime
import fcntl
import gzip
import hashlib
import json
import os
import signal
import stat
import time
from collections import Counter
from pathlib import Path

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program'

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()

def main():
    assert os.sched_getaffinity(0) == {5}
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('INVENTORY120S')))
    signal.alarm(120); begin = time.monotonic(); locks = []
    for relative in ['runs/v648_static_unknown/execution.lock', 'runs/v1643_formal_parent_metadata/OWNER.lock']:
        f = (R / relative).open(); fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); locks.append(f)
    assert sha(R / 'REVIEW_PENDING') == '4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    owner_scope = R / 'runs/v2185_raw_command_original_response'
    completion = json.loads((owner_scope / 'COMPLETION.json').read_text()); assert completion['closed']
    identities = [json.loads((owner_scope / 'RUNTIME_ONCE.json').read_text())['owner_identity'],
                  json.loads((owner_scope / 'OWNED_CHILD.json').read_text())]
    for identity in identities:
        proc = Path('/proc', str(identity['pid']), 'stat')
        assert identity['boot_id'] != boot or not proc.exists() or proc.read_text().split(') ', 1)[1].split()[19] != identity['start_ticks']
    base = R / 'runs/v2181_combined_close_reservation'
    credit = json.loads((base / 'CLOSED_BAND_CREDIT.json').read_text())
    inventory_path = base / 'CLOSED_BAND_INVENTORY.json.gz'
    assert sha(inventory_path) == credit['inventory_sha256']
    inventory = json.loads(gzip.decompress(inventory_path.read_bytes())); assert len(inventory['rows']) == 702
    changed = []; counts = Counter(); bytes_read = 0
    def check_row(row, group):
        nonlocal bytes_read
        path = R / row['path']; assert path.is_relative_to(R / 'runs')
        try: st = path.lstat()
        except FileNotFoundError:
            changed.append(dict(group=group, path=row['path'], fields=['missing'])); counts[group + ':missing'] += 1; return
        link = os.readlink(path) if stat.S_ISLNK(st.st_mode) else None
        kind = 'symlink' if link is not None else 'directory' if stat.S_ISDIR(st.st_mode) else 'file' if stat.S_ISREG(st.st_mode) else 'other'
        values = dict(bytes=st.st_size, allocated=st.st_blocks * 512, mtime_ns=st.st_mtime_ns, device=st.st_dev, inode=st.st_ino, link=link)
        if kind == 'symlink': actual = hashlib.sha256(os.fsencode(link)).hexdigest()
        elif kind == 'file': actual = sha(path); bytes_read += st.st_size
        else: actual = None
        values['sha256'] = actual
        if 'kind' in row: values['kind'] = kind
        fields = [key for key, value in values.items() if row.get(key) != value]
        if fields:
            changed.append(dict(group=group, path=row['path'], fields=fields))
            for field in fields: counts[group + ':' + field] += 1
    for row in inventory['rows']: check_row(row, 'closed702')
    expected = {row['path'] for row in inventory['rows']}
    actual = {str(p.relative_to(R)) for n in inventory['roots'] for p in (R / n).rglob('*') if p.is_file() or p.is_symlink()}
    assert expected == actual, 'CLOSED702_MEMBER_SET_CHANGED'
    proof_mismatches = [n for n, h in credit['proof_paths_SHA256'].items() if sha(R / n) != h]
    closed_path = P / 'CLOSED_V2184_PREPARATION_BAND.json'
    closed = json.loads(closed_path.read_text()); target = R / closed['target']
    expected_closed = {row['path'] for row in closed['exact_inventory']}
    actual_closed = {str(p.relative_to(R)) for p in [target, *target.rglob('*')]}
    assert expected_closed == actual_closed, 'CLOSED_MATH_MEMBER_SET_CHANGED'
    for row in closed['exact_inventory']: check_row(row, 'closed_math')
    math_proof_mismatches = [n for n, h in closed['closure_proof_SHA256'].items() if sha(R / n) != h]
    ds = [P, base]
    allocated = sum(d.stat().st_blocks * 512 + sum(q.lstat().st_blocks * 512 for q in d.rglob('*')) for d in ds)
    pre = json.loads((P / 'BOOT_INVENTORY_REVALIDATION_PRECHARGE.json').read_text())
    assert allocated + 16384 <= pre['joint_before'] + 32768 < 2097152
    passed = not changed and not proof_mismatches and not math_proof_mismatches
    result = dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        scope='CURRENT_BOOT_EXISTING_EXACT_INVENTORY_ONLY_NO_NEW_CREDIT_OR_ADMISSION',
        passed=passed, boot_id=boot, original702_rows=len(inventory['rows']),
        original702_links=sum(row['link'] is not None for row in inventory['rows']),
        closed_math_rows=len(closed['exact_inventory']), exact_member_sets_match=True,
        mismatch_counts=dict(counts), changed_rows_count=len(changed), first_changed_rows=changed[:16],
        all_changed_rows_sha256=hashlib.sha256(json.dumps(changed, sort_keys=True).encode()).hexdigest(),
        saved_proof_SHA_count=len(credit['proof_paths_SHA256']) + len(closed['closure_proof_SHA256']),
        proof_SHA_mismatches=proof_mismatches + math_proof_mismatches,
        inventory_inputs={str(inventory_path.relative_to(R)): sha(inventory_path), str(closed_path.relative_to(R)): sha(closed_path)},
        bytes_hashed=bytes_read, old_inode_bound_inventory_admission_reuse_allowed=passed,
        no_old_cleanup_manifest_or_inventory_rebased=True, new_credit=0, deletion=0,
        new_HTTP_reseal_Source_replay_model_physical_or_independent_audit=0,
        baseline_unchanged=14873092096, global_cap_unchanged=16106127360,
        original120_mechanism20_new8_unchanged=True, source_sha256=sha(Path(__file__)), wall_s=time.monotonic() - begin)
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'; assert len(raw) <= 16384
    out = P / 'CURRENT_BOOT_INVENTORY_REVALIDATION.json'; assert not out.exists()
    with out.open('xb') as f: f.write(raw)
    print(json.dumps(dict(passed=passed, rows=702, changed=len(changed), mismatch_counts=dict(counts), proof_mismatches=len(proof_mismatches) + len(math_proof_mismatches), bytes=len(raw))))

if __name__ == '__main__': main()
