"""Bounded case budget and immutable source metadata; no admission."""
from pathlib import Path
from experiments.v2302_integrated_psf_capability.terminal_budget import BYTES as TERMINAL_BYTES
from experiments.v2254_normal_support_capture.normal_contract import (
    Envelope, prefix_and_closure_bytes)
from experiments.v2247_planned_exception_channel.channel import plan
from experiments.v2286_applied_journal_reservation.journal import journal_bound

NORMAL_POOL = 80 * 1024**2  # initializer, caches, all optimizer/log/recipe/audit IO
RESERVED_KEYS = frozenset((
    'original-applied-journal',
    'independent-fullstate-byte-audit-proof',
    'original-contract-terminal-metadata',
    'canonical-physical-prefix',
))


def estimate():
    physical = prefix_and_closure_bytes(Envelope(53, (), (), 69, 480, 464), 2900)
    exceptional = plan(53, catalog_upper=1048576, error_text_upper=1048576)
    items = dict(
        physical_capture_Nplus1_and_failed_frame=physical['sufficient_total'],
        complete_native_exception_channel=exceptional.reservation,
        original_journal=journal_bound(2900),
        original_terminal=TERMINAL_BYTES,
        independent_byte_audit=16384,
        original_error_reserve=65536,
        all_other_writer_debits=NORMAL_POOL)
    total = sum(items.values())
    if total > 234881024:
        raise ValueError('V2302_WHOLE_CASE_EXCEEDS_ORIGINAL_TASK_CAP')
    return dict(
        items=items, conservative_case_upper=total, task_cap=234881024,
        margin=234881024-total, constructor_scans_source_count=2,
        normal_native=500, complete_stop=2200, error_stop=200,
        maximum_actual=2900, no_compression_credit=True,
        runtime_admitted=False,
        unresolved=['actual source/ELF/initializer identity',
                    'source-bound accepted/failure record schema',
                    'bounded complete exception text',
                    'independent scientific prerequisite evidence'])


def bind_quota(parent):
    """Add a stricter debit ceiling; all original quota equations still run."""
    class Quota(parent):
        def __init__(self, output, limits):
            super().__init__(output, limits)
            if limits['maximum_actual_native'] != 2900:
                raise ValueError('V2302_WRONG_NATIVE_CEILING')
            self.normal_debited = 0
            self.complete_budget = estimate()
            # Check the actual all-runs census before the first hold or model.
            self.admit(self.complete_budget['conservative_case_upper'],
                       'V2302_COMPLETE_CASE_PRE_ADMISSION')

        def charge_write(self, path, size):
            reserved = bool(self.spending.intersection(RESERVED_KEYS))
            if not reserved:
                if size < 0 or self.normal_debited + size > NORMAL_POOL:
                    raise ValueError('V2302_FULL_NORMAL_EVIDENCE_POOL_EXHAUSTED')
            super().charge_write(path, size)
            if not reserved:
                # Never return credit after compression, replacement or close.
                self.normal_debited += size

    return Quota


def write_new(path, value):
    import json
    import os
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()
    if len(raw) > 65536:
        raise ValueError('OWNER_METADATA_CAP')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def inherit(path, value, depth=0):
    import json
    import hashlib
    root = Path(__file__).resolve().parents[2]
    if path.name != 'SOURCE_FREEZE.json' or 'inherit_freeze_path' not in value:
        return value
    parent = root / value['inherit_freeze_path']
    if depth > 63 or not parent.is_relative_to(root) or parent.is_symlink():
        raise ValueError('SOURCE_INHERITANCE_PATH')
    raw = parent.read_bytes()
    if hashlib.sha256(raw).hexdigest() != value['inherit_freeze_sha256']:
        raise ValueError('SOURCE_INHERITANCE_SHA')
    base = inherit(parent, json.loads(raw), depth+1)['files']
    return dict(value, files=dict(base, **value['files']))
