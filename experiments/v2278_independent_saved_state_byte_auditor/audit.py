"""Reusable CPU2 saved-byte auditor. Caller owns both original locks.

Exact already-executed case loop; no old auditor, NumPy or model dependency.
Only saved-state consistency is checked; this returns no scientific admission.
"""
import hashlib, zipfile, os
from .reader import FIELDS, payload, members, exact, compare_bytes

def audit_records(paths, n):
    assert type(n) is int and 0 < n <= 60000
    assert os.sched_getaffinity(0) == {2}
    checks = []
    negative = []
    with zipfile.ZipFile(paths['initial']) as initial, zipfile.ZipFile(paths['nplus1']) as full, zipfile.ZipFile(paths['trace']) as trace:
        members(initial, FIELDS)
        members(full, FIELDS)
        members(trace, [*FIELDS, 'clearance', 'self_margin'])
        for (name, shape) in FIELDS.items():
            row_bytes = 8 * __import__('math').prod(shape)
            with payload(initial, name, shape) as (fi, si), payload(full, name, (n + 1, *shape)) as (ff, sf), payload(trace, name, (n, *shape)) as (ft, st):
                first = exact(ff, row_bytes)
                origin = exact(fi, si)
                same_initial = first == origin
                a = hashlib.sha256()
                b = hashlib.sha256()
                left = st
                offset = 0
                first_bad = None
                while left:
                    take = min(65536, left)
                    x = exact(ff, take)
                    y = exact(ft, take)
                    a.update(x)
                    b.update(y)
                    if x != y and first_bad is None:
                        first_bad = offset + next((i for (i, (u, v)) in enumerate(zip(x, y)) if u != v))
                    offset += take
                    left -= take
                checks.append(dict(field=name, initial_bytes=si, native_bytes=st, initial_bitwise_equal=same_initial, all_native_bits_equal=first_bad is None, nplus1_tail_SHA256=a.hexdigest(), trace_SHA256=b.hexdigest(), first_mismatching_byte=first_bad))
                if name == 'ctrl':
                    changed = bytes([origin[0] ^ 1]) + origin[1:]
                    try:
                        compare_bytes(origin, changed)
                    except AssertionError as e:
                        negative.append(dict(case='one_control_bit_flip_in_RAM', refusal=str(e)))
        for name in ['clearance', 'self_margin']:
            with payload(trace, name, (n,)) as (f, size):
                h = hashlib.sha256()
                left = size
                while left:
                    take = min(65536, left)
                    h.update(exact(f, take))
                    left -= take
        try:
            with payload(full, 'qpos', (n, 20)):
                raise AssertionError('NEGATIVE_SHAPE_ACCEPTED')
        except AssertionError as e:
            assert str(e) == 'NPY_SHAPE_MISMATCH'
            negative.append(dict(case='missing_Nplus1_initial_row_in_expected_shape', refusal=str(e)))
    return dict(passed=all((c['initial_bitwise_equal'] and c['all_native_bits_equal'] for c in checks)), fields=checks, negative_refusals=negative, native_rows=n)
